#include "EventStatsRunAction.hh"
#include "GitCommit.hh"
#include "ICRP110PhantomConstruction.hh"
#include "ICRP110PhantomPrimaryGeneratorAction.hh"
#include "PhysicsListName.hh"
#include "QualityFactor.hh"

#include "G4Alpha.hh"
#include "G4EmCalculator.hh"
#include "G4Event.hh"
#include "G4GenericMessenger.hh"
#include "G4HCofThisEvent.hh"
#include "G4LogicalVolume.hh"
#include "G4LogicalVolumeStore.hh"
#include "G4Material.hh"
#include "G4ParticleDefinition.hh"
#include "G4PrimaryParticle.hh"
#include "G4PrimaryVertex.hh"
#include "G4Proton.hh"
#include "G4RunManager.hh"
#include "G4Step.hh"
#include "G4Track.hh"
#include "G4TransportationProcessType.hh"
#include "G4VPhysicalVolume.hh"
#include "G4VProcess.hh"
#include "G4VTouchable.hh"
#include "G4SDManager.hh"
#include "G4SystemOfUnits.hh"
#include "G4THitsMap.hh"
#include "G4Threading.hh"
#include "G4Version.hh"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <limits>
#include <map>
#include <mutex>
#include <sstream>
#include <stdexcept>
#include <tuple>
#include <unordered_map>

namespace {

[[noreturn]] void Fail(const G4String& message)
{
  G4Exception("EventStats", "EventStats001", FatalException, message);
  throw std::runtime_error(message);  // no se alcanza; satisface [[noreturn]]
}

thread_local EventStatsRun* gCurrentRun = nullptr;

// Bins de LET (R2): 0 = sin LET (particula neutra o sin poder de frenado,
// con Q = 1), 1 = menos de 0.1 keV/um, 2..31 = 30 bins logaritmicos de 0.1 a
// 1000 keV/um, 32 = 1000 keV/um o mas.
constexpr G4int kLetLogBins = 30;
constexpr G4int kLetSlots = kLetLogBins + 3;
constexpr G4double kLetLow = 0.1, kLetHigh = 1000.;  // keV/um

G4double LetEdge(G4int k) { return kLetLow * std::pow(kLetHigh / kLetLow, G4double(k) / kLetLogBins); }

// R4: donde nacio lo que llevo la energia al fantoma. Una traza que nace en el
// fantoma hereda el origen de su madre; el primario es «primario».
enum Origin { kPrimary, kVacuum, kHull, kPassive, kCabin, kCoils, kPhantom, kOrigins = kPhantom };
const char* const kOriginNames[] = {"primario", "vacio", "casco", "capa_pasiva", "cabina", "bobinas"};

// R3: tipo de particula que deposita.
enum ParticleClass { kProton, kIonZ1, kHelium, kHeavyIon, kElectron, kOtherCharged, kNeutral, kClasses };
const char* const kClassNames[] = {"proton", "deuteron_triton", "helio", "ion_Z>2", "electron_positron",
                                   "otra_cargada", "neutra"};

G4int ClassOf(const G4ParticleDefinition* particle)
{
  const G4int pdg = particle->GetPDGEncoding();
  if (particle->GetPDGCharge() == 0.) return kNeutral;
  if (pdg == 2212) return kProton;
  if (std::abs(pdg) == 11) return kElectron;
  if (pdg >= 1000000000) {  // nucleos: 10LZZZAAAI
    const G4int z = (pdg / 10000) % 1000;
    return z <= 1 ? kIonZ1 : z == 2 ? kHelium : kHeavyIon;
  }
  return kOtherCharged;
}

std::size_t LetSlot(G4double let)
{
  if (!(let > 0.)) return 0;
  if (let < kLetLow) return 1;
  if (let >= kLetHigh) return kLetSlots - 1;
  const auto k = static_cast<G4int>(kLetLogBins * std::log(let / kLetLow) / std::log(kLetHigh / kLetLow));
  return 2 + std::min(k, kLetLogBins - 1);
}

}  // namespace

// LET no restringido en agua (keV/um) de cada tipo de particula cargada y la
// integral de Q(L(E)) en energia, en una grilla logaritmica de energia
// cinetica por nucleon (de 1 keV/n a 1 TeV/n, 25 puntos por decada). Cada
// hilo llena la suya la primera vez que aparece cada tipo, con
// G4EmCalculator (poder de frenado electronico sin corte).
class LetTable {
 public:
  struct Curve {
    G4bool valid = false;
    G4double lnE0 = 0., dlnE = 0.;
    std::vector<G4double> energy, let, cumulative;  // MeV, keV/um, MeV (integral de Q dE)
    G4double Let(G4double e) const;
    G4double Cumulative(G4double e) const;
  };
  const Curve& Of(const G4ParticleDefinition* particle);

 private:
  std::unordered_map<const G4ParticleDefinition*, Curve> fCurves;
  G4EmCalculator fCalculator;
  const G4Material* fWater = nullptr;
};

const LetTable::Curve& LetTable::Of(const G4ParticleDefinition* particle)
{
  auto [it, inserted] = fCurves.try_emplace(particle);
  Curve& c = it->second;
  if (!inserted) return c;
  if (!fWater) {
    fWater = G4Material::GetMaterial("G4_WATER", false);
    if (!fWater) Fail("Falta G4_WATER: ICRP110PhantomConstruction lo crea para el LET de Q(L)");
  }
  constexpr G4int perDecade = 25, decades = 9;
  const G4double nucleons = std::max(1, particle->GetBaryonNumber());
  c.lnE0 = std::log(1e-3 * nucleons);
  c.dlnE = std::log(10.) / perDecade;
  const G4int n = decades * perDecade + 1;
  c.energy.resize(n);
  c.let.resize(n);
  c.cumulative.resize(n);
  for (G4int i = 0; i < n; ++i) {
    c.energy[i] = std::exp(c.lnE0 + i * c.dlnE);
    const G4double dedx = fCalculator.ComputeElectronicDEDX(c.energy[i] * MeV, particle, fWater);
    c.let[i] = std::isfinite(dedx) && dedx > 0. ? dedx / (keV / um) : 0.;
    c.valid = c.valid || c.let[i] > 0.;
  }
  // Integral de Q(L(E)) dE: constante bajo la grilla, trapecios en la grilla.
  c.cumulative[0] = c.energy[0] * QualityFactorICRP60(c.let[0]);
  for (G4int i = 1; i < n; ++i)
    c.cumulative[i] = c.cumulative[i - 1] + 0.5 * (QualityFactorICRP60(c.let[i - 1]) + QualityFactorICRP60(c.let[i]))
                                              * (c.energy[i] - c.energy[i - 1]);
  return c;
}

G4double LetTable::Curve::Let(G4double e) const
{
  const G4double x = (std::log(std::max(e, 1e-300)) - lnE0) / dlnE;
  if (x <= 0.) return let.front();
  const auto i = static_cast<std::size_t>(x);
  if (i + 1 >= let.size()) return let.back();
  const G4double f = x - i;
  if (let[i] > 0. && let[i + 1] > 0.) return std::exp((1. - f) * std::log(let[i]) + f * std::log(let[i + 1]));
  return (1. - f) * let[i] + f * let[i + 1];
}

G4double LetTable::Curve::Cumulative(G4double e) const
{
  if (e <= energy.front()) return e * QualityFactorICRP60(let.front());
  if (e >= energy.back()) return cumulative.back() + (e - energy.back()) * QualityFactorICRP60(let.back());
  const auto i = static_cast<std::size_t>((std::log(e) - lnE0) / dlnE);
  const std::size_t j = std::min(i, energy.size() - 2);
  const G4double f = (e - energy[j]) / (energy[j + 1] - energy[j]);
  return (1. - f) * cumulative[j] + f * cumulative[j + 1];
}

namespace {

// Mismo recorrido de archivos que ICRP110UserScoreWriter::DumpQuantityToFile:
// Data.dat da las rebanadas y cada rebanada el organ_id de sus voxels.
std::shared_ptr<EventStatsTables> LoadTables(const EventStatsConfig& config)
{
  auto tables = std::make_shared<EventStatsTables>();
  const G4String sexDir = config.sex == "male" ? "AM" : "AF";
  const G4String prefix = config.sex == "male" ? "Male" : "Female";
  G4String dataName;
  if (config.section == "head") dataName = prefix + "Head.dat";
  else if (config.section == "trunk") dataName = prefix + "Trunk.dat";
  else dataName = prefix + "Data.dat";
  std::ifstream data("ICRPdata/" + dataName);
  if (!data) Fail("No se pudo abrir ICRPdata/" + dataName);
  G4int nSlices = 0, nx = 0, ny = 0;
  data >> nSlices >> nx >> ny;
  for (G4int i = 0; i < 58; ++i) data.ignore(256, '\n');
  std::vector<G4String> slices(nSlices);
  for (auto& name : slices) data >> name;
  if (!data) Fail("Data.dat incompleto: " + dataName);

  std::vector<G4int> organOfVoxel;
  organOfVoxel.reserve(static_cast<std::size_t>(nx) * ny * nSlices);
  for (const auto& name : slices) {
    std::ifstream slice("ICRPdata/ICRP110_g4dat/" + sexDir + "/" + name);
    G4int a = 0, b = 0, c = 0;
    if (!(slice >> a >> b >> c)) Fail("No se pudo leer la rebanada " + name);
    for (G4int i = 0; i < nx * ny; ++i) {
      G4int id = 0;
      if (!(slice >> id)) Fail("Rebanada incompleta " + name);
      organOfVoxel.push_back(id);
    }
  }
  tables->nx = nx;
  tables->ny = ny;
  tables->nz = nSlices;
  // Indice de malla (G4VScoreWriter::GetIndex) = x*ny*nz + y*nz + z;
  // voxel del fantoma = x + nx*y + nx*ny*z.
  tables->organOfMeshIndex.resize(organOfVoxel.size());
  G4int maxOrgan = 141;
  for (G4int x = 0; x < nx; ++x)
    for (G4int y = 0; y < ny; ++y)
      for (G4int z = 0; z < nSlices; ++z) {
        G4int organ = organOfVoxel[x + nx * y + nx * ny * z];
        tables->organOfMeshIndex[(static_cast<std::size_t>(x) * ny + y) * nSlices + z] = organ;
        maxOrgan = std::max(maxOrgan, organ);
      }

  std::vector<std::tuple<G4String, G4int, G4double>> entries;
  if (!config.categoryFile.empty()) {
    std::ifstream categories(config.categoryFile);
    if (!categories) Fail("No se pudo abrir " + config.categoryFile);
    std::string line;
    while (std::getline(categories, line)) {
      if (line.empty() || line[0] == '#') continue;
      std::istringstream fields(line);
      G4String name;
      G4int organ = 0;
      G4double weight = 0;
      if (!(fields >> name >> organ >> weight) || organ < 0)
        Fail("Linea invalida en " + config.categoryFile + ": " + line);
      entries.emplace_back(name, organ, weight);
      maxOrgan = std::max(maxOrgan, organ);
    }
  }
  tables->nOrgans = maxOrgan + 1;
  tables->categoriesOfOrgan.resize(tables->nOrgans);
  for (const auto& [name, organ, weight] : entries) {
    auto it = std::find(tables->categoryNames.begin(), tables->categoryNames.end(), name);
    G4int index = static_cast<G4int>(it - tables->categoryNames.begin());
    if (it == tables->categoryNames.end()) tables->categoryNames.push_back(name);
    tables->categoriesOfOrgan[organ].emplace_back(index, weight);
  }
  return tables;
}

std::shared_ptr<const EventStatsTables> SharedTables(const EventStatsConfig& config)
{
  static std::mutex mutex;
  static std::map<std::tuple<G4String, G4String, G4String>, std::shared_ptr<const EventStatsTables>> cache;
  std::lock_guard<std::mutex> lock(mutex);
  auto key = std::make_tuple(config.sex, config.section, config.categoryFile);
  auto& slot = cache[key];
  if (!slot) slot = LoadTables(config);
  return slot;
}

}  // namespace

void EventStatsAccumulator::Resize(std::size_t n)
{
  s1.assign(n, 0.);
  s2.assign(n, 0.);
  s3.assign(n, 0.);
  s4.assign(n, 0.);
  sdq.assign(n, 0.);
  maxValue.assign(n, 0.);
  nNonZero.assign(n, 0.);
  maxEvent.assign(n, -1);
}

void EventStatsAccumulator::Add(std::size_t i, G4double value, G4long eventId)
{
  s1[i] += value;
  const G4double v2 = value * value;
  s2[i] += v2;
  s3[i] += v2 * value;
  s4[i] += v2 * v2;
  nNonZero[i] += 1;
  if (value > maxValue[i]) {
    maxValue[i] = value;
    maxEvent[i] = eventId;
  }
}

void EventStatsAccumulator::Merge(const EventStatsAccumulator& other)
{
  nEvents += other.nEvents;
  for (std::size_t i = 0; i < s1.size(); ++i) {
    s1[i] += other.s1[i];
    s2[i] += other.s2[i];
    s3[i] += other.s3[i];
    s4[i] += other.s4[i];
    sdq[i] += other.sdq[i];
    nNonZero[i] += other.nNonZero[i];
    if (other.maxValue[i] > maxValue[i]) {
      maxValue[i] = other.maxValue[i];
      maxEvent[i] = other.maxEvent[i];
    }
  }
}

EventStatsRun::EventStatsRun(const EventStatsConfig& config)
  : fConfig(config), fLetTable(std::make_unique<LetTable>())
{
  std::sort(fConfig.checkpoints.begin(), fConfig.checkpoints.end());
  fTables = SharedTables(fConfig);
  const std::size_t segments = fConfig.checkpoints.size() + 1;
  const std::size_t nCategories = fTables->categoryNames.size();
  for (auto* accs : {&fOrgans, &fOrgansQ}) {
    accs->resize(segments);
    for (auto& acc : *accs) acc.Resize(fTables->nOrgans);
  }
  for (auto* accs : {&fCategories, &fCategoriesQ}) {
    accs->resize(segments);
    for (auto& acc : *accs) acc.Resize(nCategories);
  }
  fEventOrgan.assign(fTables->nOrgans, 0.);
  fEventOrganQ.assign(fTables->nOrgans, 0.);
  fEventCategory.assign(nCategories, 0.);
  fEventCategoryQ.assign(nCategories, 0.);
  fLet.assign(static_cast<std::size_t>(fTables->nOrgans) * kLetSlots, 0.);
  fOrigin.assign(static_cast<std::size_t>(fTables->nOrgans) * kOrigins * kClasses * 2, 0.);
  // Los voxels del fantoma (G4PVParameterised "phantom", ICRP110PhantomConstruction).
  fVoxelVolume = G4LogicalVolumeStore::GetInstance()->GetVolume("phantom", false);
  if (!fVoxelVolume) Fail("No existe el volumen logico 'phantom' (voxels del fantoma)");
  if (const auto* generator = dynamic_cast<const ICRP110PhantomPrimaryGeneratorAction*>(
        G4RunManager::GetRunManager()->GetUserPrimaryGeneratorAction()))
    fSource = generator->Describe();
  gCurrentRun = this;
}

EventStatsRun::~EventStatsRun()
{
  if (gCurrentRun == this) gCurrentRun = nullptr;
}

EventStatsRun* EventStatsRun::Current() { return gCurrentRun; }

std::size_t EventStatsRun::SegmentOf(G4long eventId) const
{
  const auto& c = fConfig.checkpoints;
  return static_cast<std::size_t>(std::upper_bound(c.begin(), c.end(), eventId) - c.begin());
}

G4bool EventStatsRun::Accumulate(std::vector<G4double>& perOrgan, EventStatsAccumulator& organs,
                                 std::vector<G4double>& perCategory, G4long eventId)
{
  G4bool anyCategory = false;
  for (G4int organ : fTouched) {
    const G4double e = perOrgan[organ];
    if (e != 0.) organs.Add(organ, e, eventId);
    for (const auto& [category, weight] : fTables->categoriesOfOrgan[organ]) {
      perCategory[category] += weight * e;
      anyCategory = true;
    }
    perOrgan[organ] = 0.;
  }
  return anyCategory;
}

void EventStatsRun::RecordEvent(const G4Event* event)
{
  G4Run::RecordEvent(event);
  const G4long eventId = event->GetEventID();
  const std::size_t segment = SegmentOf(eventId);
  for (auto* accs : {&fOrgans, &fCategories, &fOrgansQ, &fCategoriesQ}) (*accs)[segment].nEvents += 1;

  // La malla de scoring, si existe, solo se compara con los pasos (en toda la corrida).
  auto* hce = event->GetHCofThisEvent();
  if (hce && fCollectionId == -2) fCollectionId = G4SDManager::GetSDMpointer()->GetCollectionID(fConfig.collection);
  if (auto* hits = hce && fCollectionId >= 0 ? dynamic_cast<G4THitsMap<G4double>*>(hce->GetHC(fCollectionId))
                                             : nullptr) {
    fMeshSeen = true;
    for (const auto& [index, value] : *hits->GetMap()) fMeshEnergy += *value / joule;
  }

  for (G4int organ : fTouched) {
    const G4double dq = fEventOrgan[organ] * fEventOrganQ[organ];
    fOrgans[segment].sdq[organ] += dq;
    fOrgansQ[segment].sdq[organ] += dq;
  }
  const G4bool any = Accumulate(fEventOrgan, fOrgans[segment], fEventCategory, eventId);
  Accumulate(fEventOrganQ, fOrgansQ[segment], fEventCategoryQ, eventId);
  fTouched.clear();
  fOriginOfTrack.clear();
  if (!any) return;
  for (std::size_t c = 0; c < fEventCategory.size(); ++c) {
    if (fEventCategory[c] != 0.) fCategories[segment].Add(c, fEventCategory[c], eventId);
    if (fEventCategoryQ[c] != 0.) fCategoriesQ[segment].Add(c, fEventCategoryQ[c], eventId);
    const G4double dq = fEventCategory[c] * fEventCategoryQ[c];
    fCategories[segment].sdq[c] += dq;
    fCategoriesQ[segment].sdq[c] += dq;
  }
  if (!fConfig.perEventFile.empty()) {
    // R8: energia cinetica del primario, para analizar la respuesta dentro de un estrato;
    // R5: su peso.
    const G4PrimaryVertex* vertex = event->GetPrimaryVertex(0);
    const G4PrimaryParticle* primary = vertex ? vertex->GetPrimary(0) : nullptr;
    std::vector<G4double> row(fEventCategory);
    row.insert(row.end(), fEventCategoryQ.begin(), fEventCategoryQ.end());
    row.push_back(primary ? primary->GetKineticEnergy() / MeV : std::numeric_limits<G4double>::quiet_NaN());
    row.push_back(fEventWeight);
    fPerEvent.emplace_back(eventId, std::move(row));
  }
  std::fill(fEventCategory.begin(), fEventCategory.end(), 0.);
  std::fill(fEventCategoryQ.begin(), fEventCategoryQ.end(), 0.);
}

void EventStatsRun::Merge(const G4Run* run)
{
  const auto* other = static_cast<const EventStatsRun*>(run);
  for (std::size_t s = 0; s < fOrgans.size(); ++s) {
    fOrgans[s].Merge(other->fOrgans[s]);
    fCategories[s].Merge(other->fCategories[s]);
    fOrgansQ[s].Merge(other->fOrgansQ[s]);
    fCategoriesQ[s].Merge(other->fCategoriesQ[s]);
  }
  for (std::size_t i = 0; i < fLet.size(); ++i) fLet[i] += other->fLet[i];
  for (std::size_t i = 0; i < fOrigin.size(); ++i) fOrigin[i] += other->fOrigin[i];
  fMeshEnergy += other->fMeshEnergy;
  if (fSource.empty()) fSource = other->fSource;
  fMeshSeen = fMeshSeen || other->fMeshSeen;
  fPerEvent.insert(fPerEvent.end(), other->fPerEvent.begin(), other->fPerEvent.end());
  fTruncatedTracks += other->fTruncatedTracks;
  fTruncatedPrimaries += other->fTruncatedPrimaries;
  fTruncatedEnergy += other->fTruncatedEnergy;
  fWeightSum += other->fWeightSum;
  fWeightSum2 += other->fWeightSum2;
  fWeightMin = std::min(fWeightMin, other->fWeightMin);
  fWeightMax = std::max(fWeightMax, other->fWeightMax);
  fForeignWeightTracks += other->fForeignWeightTracks;
  G4Run::Merge(run);
}

void EventStatsRun::AddStep(const G4Step* step)
{
  const G4StepPoint* pre = step->GetPreStepPoint();
  // R6: trazas cortadas por el limite de longitud (G4UserSpecialCuts).
  const G4VProcess* process = step->GetPostStepPoint()->GetProcessDefinedStep();
  if (process && process->GetProcessType() == fGeneral && process->GetProcessSubType() == USER_SPECIAL_CUTS) {
    fTruncatedTracks += 1;
    if (step->GetTrack()->GetParentID() == 0) fTruncatedPrimaries += 1;
    fTruncatedEnergy += pre->GetKineticEnergy();
  }

  // Energia depositada en un voxel del fantoma (R1, R10) y ponderada con Q(L) (R2).
  const G4double deposit = step->GetTotalEnergyDeposit();
  if (deposit <= 0. || pre->GetPhysicalVolume()->GetLogicalVolume() != fVoxelVolume) return;
  // Voxel: copia del parametrizado en z, replicas en x (madre) y en y (abuela).
  const G4VTouchable* touchable = pre->GetTouchable();
  const G4int iz = touchable->GetReplicaNumber(0);
  const G4int ix = touchable->GetReplicaNumber(1);
  const G4int iy = touchable->GetReplicaNumber(2);
  const auto& t = *fTables;
  if (ix < 0 || ix >= t.nx || iy < 0 || iy >= t.ny || iz < 0 || iz >= t.nz)
    Fail("Voxel fuera de la tabla de organos: /eventStats/phantomSex o phantomSection no son los del fantoma");
  const G4int organ = t.organOfMeshIndex[(static_cast<std::size_t>(ix) * t.ny + iy) * t.nz + iz];

  // Q medio del paso: integral de Q(L(E)) dE entre E_pre - deposito y E_pre
  // (frenado continuo de la particula que deposita), sobre el deposito. Las
  // particulas neutras (depositos locales por debajo de los cortes) llevan
  // Q = 1 y van al bin sin LET.
  G4double q = 1., let = 0.;
  const G4ParticleDefinition* particle = step->GetTrack()->GetDefinition();
  if (particle->GetPDGCharge() != 0.) {
    const LetTable::Curve& curve = fLetTable->Of(particle);
    if (curve.valid) {
      const G4double high = pre->GetKineticEnergy() / MeV;
      const G4double low = std::max(high - deposit / MeV, 0.);
      q = high > low ? (curve.Cumulative(high) - curve.Cumulative(low)) / (high - low)
                     : QualityFactorICRP60(curve.Let(high));
      let = curve.Let(0.5 * (high + low));
    }
  }
  const G4double energy = deposit * pre->GetWeight() / joule;
  if (fEventOrgan[organ] == 0.) fTouched.push_back(organ);
  fEventOrgan[organ] += energy;
  fEventOrganQ[organ] += q * energy;
  fLet[static_cast<std::size_t>(organ) * kLetSlots + LetSlot(let)] += energy;
  const auto origin = fOriginOfTrack.find(step->GetTrack()->GetTrackID());
  const std::size_t k = ((static_cast<std::size_t>(organ) * kOrigins
                          + (origin != fOriginOfTrack.end() ? origin->second : kPrimary)) * kClasses
                         + ClassOf(particle)) * 2;
  fOrigin[k] += energy;
  fOrigin[k + 1] += q * energy;
}

void EventStatsSteppingAction::UserSteppingAction(const G4Step* step)
{
  if (auto* run = EventStatsRun::Current()) run->AddStep(step);
}

G4int EventStatsRun::RegionOf(const G4LogicalVolume* volume)
{
  auto [it, inserted] = fRegionOfVolume.try_emplace(volume, kCoils);
  if (inserted && volume) {
    const G4String& name = volume->GetName();
    // Nombres de ICRP110PhantomConstruction; lo que no es nave ni fantoma son las bobinas importadas.
    if (name == "logicalWorld" || name == "MagnetEnvelope") it->second = kVacuum;
    else if (name == "ShipHull") it->second = kHull;
    else if (name.rfind("PassiveLayer_", 0) == 0) it->second = kPassive;
    else if (name == "ShipInterior") it->second = kCabin;
    else if (name == "phantomContainer" || name == "RepY" || name == "RepX" || name == "phantom")
      it->second = kPhantom;
  }
  return it->second;
}

void EventStatsRun::StartTrack(const G4Track* track)
{
  // R5: cada primario trae su peso (1 sin sesgo de la fuente) y todas sus
  // secundarias lo heredan; el scorer multiplica cada deposito por el peso.
  const G4double weight = track->GetWeight();
  G4int origin = kPrimary;
  if (track->GetParentID() == 0) {
    fEventWeight = weight;
    fWeightSum += weight;
    fWeightSum2 += weight * weight;
    fWeightMin = std::min(fWeightMin, weight);
    fWeightMax = std::max(fWeightMax, weight);
  } else {
    if (weight != fEventWeight) fForeignWeightTracks += 1;
    origin = RegionOf(track->GetVolume() ? track->GetVolume()->GetLogicalVolume() : nullptr);
    if (origin == kPhantom) {
      const auto parent = fOriginOfTrack.find(track->GetParentID());
      origin = parent != fOriginOfTrack.end() ? parent->second : kPrimary;
    }
  }
  fOriginOfTrack[track->GetTrackID()] = origin;
}

void EventStatsTrackingAction::PreUserTrackingAction(const G4Track* track)
{
  if (auto* run = EventStatsRun::Current()) run->StartTrack(track);
}

void EventStatsRun::Write() const
{
  std::ofstream out(fConfig.output);
  if (!out) Fail("No se pudo escribir " + fConfig.output);
  out << std::setprecision(17);
  out << "# EventStats v2: una fila por (checkpoint, organo|categoria); valores en J por evento.\n"
      << "# Energia de los pasos dentro de los voxels del fantoma (desde el 2026-11-26).\n"
      << "# kind organ|category: energia depositada; organ_Q|category_Q: energia ponderada con\n"
      << "#   Q(L) de ICRP 60, L = LET no restringido en agua (dividida por la masa da Sv).\n"
      << "# M = eventos con event_id < checkpoint (incluye los que no depositan).\n"
      << "# mean_J = S1/M; se_mean_J = sqrt(s^2/M), s^2 = (S2 - S1^2/M)/(M-1).\n"
      << "# vov = varianza relativa de la varianza (MCNP, Pederson-Forster-Booth):\n"
      << "#   (S4 - 4 S1 S3/M + 6 S1^2 S2/M^2 - 3 S1^4/M^3) / (S2 - S1^2/M)^2 - 1/M\n"
      << "# S_DQ_J2 = suma por evento de (energia depositada)*(energia ponderada con Q), igual en\n"
      << "#   la fila sin Q y en la _Q: da la covarianza para el SE de H/D.\n"
      << "# events_total " << GetNumberOfEvent() << "\n"
      << "# collection " << fConfig.collection << " (malla: solo para comparar con los pasos)\n"
      << "# truncated_tracks " << fTruncatedTracks << " truncated_primaries " << fTruncatedPrimaries
      << " truncated_kinetic_energy_MeV " << fTruncatedEnergy / MeV << "\n"
      << "# pesos_primarios suma " << fWeightSum << " suma2 " << fWeightSum2 << " min " << fWeightMin
      << " max " << fWeightMax << " trazas_con_otro_peso " << fForeignWeightTracks
      << " (R5: la media suma/events_total es 1 dentro de su SE; sin sesgo, todos 1)\n"
      << "# category_file " << (fConfig.categoryFile.empty() ? "-" : fConfig.categoryFile) << "\n"
      << "# step_vs_mesh_rel_diff " << StepVsMeshDifference()
      << " (energia de los pasos en el fantoma frente a la malla, corrida entera)\n"
      << "# let_file " << fConfig.letOutput << " origin_file " << fConfig.originOutput << "\n"
      << "# procedencia commit " << ICRP_GIT_COMMIT << " geant4 " << G4VERSION_NUMBER << " lista_fisica "
      << PhysicsListName() << " hilos " << G4Threading::GetNumberOfRunningWorkerThreads() << "\n"
      << "# procedencia fuente " << (fSource.empty() ? "-" : fSource) << "\n"
      << "# procedencia geometria " << Geometry() << "\n"
      << "checkpoint\tM\tkind\tid\tS1_J\tS2_J2\tn_nonzero\tmax_J\tmax_event_id\tmean_J\tse_mean_J\tS3_J3\tS4_J4\tvov"
         "\tS_DQ_J2\n";
  std::vector<G4long> labels(fConfig.checkpoints.begin(), fConfig.checkpoints.end());
  labels.push_back(-1);  // -1 = corrida completa
  EventStatsAccumulator organs, categories, organsQ, categoriesQ;
  organs.Resize(fOrgans[0].s1.size());
  categories.Resize(fCategories[0].s1.size());
  organsQ.Resize(fOrgansQ[0].s1.size());
  categoriesQ.Resize(fCategoriesQ[0].s1.size());
  auto row = [&](G4long label, G4double m, const char* kind, const G4String& id,
                 const EventStatsAccumulator& acc, std::size_t i) {
    G4double mean = m > 0 ? acc.s1[i] / m : 0.;
    G4double se = 0.;
    if (m > 1) {
      G4double var = (acc.s2[i] - acc.s1[i] * acc.s1[i] / m) / (m - 1);
      se = std::sqrt(std::max(var, 0.) / m);
    }
    // VOV: sensible a los eventos grandes y raros; MCNP pide < 0.1 para
    // confiar en el IC del SE. Sin al menos 2 eventos con deposito no hay
    // varianza, y se escribe inf para que no pase ningun umbral.
    G4double vov = std::numeric_limits<G4double>::infinity();
    const G4double s1 = acc.s1[i], s2 = acc.s2[i];
    const G4double den = (s2 - s1 * s1 / m) * (s2 - s1 * s1 / m);
    if (acc.nNonZero[i] >= 2 && den > 0.) {
      const G4double num = acc.s4[i] - 4. * s1 * acc.s3[i] / m + 6. * s1 * s1 * s2 / (m * m)
                           - 3. * s1 * s1 * s1 * s1 / (m * m * m);
      vov = num / den - 1. / m;
    }
    out << label << '\t' << m << '\t' << kind << '\t' << id << '\t' << acc.s1[i] << '\t'
        << acc.s2[i] << '\t' << acc.nNonZero[i] << '\t' << acc.maxValue[i] << '\t'
        << acc.maxEvent[i] << '\t' << mean << '\t' << se << '\t' << acc.s3[i] << '\t'
        << acc.s4[i] << '\t' << vov << '\t' << acc.sdq[i] << '\n';
  };
  for (std::size_t s = 0; s < labels.size(); ++s) {
    organs.Merge(fOrgans[s]);
    categories.Merge(fCategories[s]);
    organsQ.Merge(fOrgansQ[s]);
    categoriesQ.Merge(fCategoriesQ[s]);
    const G4double m = organs.nEvents;
    for (std::size_t i = 0; i < organs.s1.size(); ++i)
      if (organs.nNonZero[i] > 0) row(labels[s], m, "organ", std::to_string(i), organs, i);
    for (std::size_t i = 0; i < categories.s1.size(); ++i)
      row(labels[s], m, "category", fTables->categoryNames[i], categories, i);
    for (std::size_t i = 0; i < organsQ.s1.size(); ++i)
      if (organsQ.nNonZero[i] > 0) row(labels[s], m, "organ_Q", std::to_string(i), organsQ, i);
    for (std::size_t i = 0; i < categoriesQ.s1.size(); ++i)
      row(labels[s], m, "category_Q", fTables->categoryNames[i], categoriesQ, i);
  }
  WriteLet();
  WriteOrigin();

  if (fConfig.perEventFile.empty()) return;
  std::ofstream per(fConfig.perEventFile);
  if (!per) Fail("No se pudo escribir " + fConfig.perEventFile);
  per << std::setprecision(17) << "# events_total " << GetNumberOfEvent()
      << " (los eventos sin deposito en ninguna categoria no aparecen; <categoria>_Q: energia"
         " ponderada con Q(L), R2; E_primario_MeV: energia cinetica total del primario, R8;"
         " peso_primario: su peso, R5)\nevent_id";
  for (const auto& name : fTables->categoryNames) per << '\t' << name;
  for (const auto& name : fTables->categoryNames) per << '\t' << name << "_Q";
  per << "\tE_primario_MeV\tpeso_primario\n";
  auto rows = fPerEvent;
  std::sort(rows.begin(), rows.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
  for (const auto& [eventId, values] : rows) {
    per << eventId;
    for (G4double v : values) per << '\t' << v;
    per << '\n';
  }
}

G4String EventStatsRun::Geometry() const
{
  const auto* detector = dynamic_cast<const ICRP110PhantomConstruction*>(
    G4RunManager::GetRunManager()->GetUserDetectorConstruction());
  return detector ? detector->Describe() : G4String("-");
}

// Los pasos y la malla ven la misma energia en el fantoma. Por organo difieren
// en ~1e-4: en algunos pasos que empiezan en una frontera entre voxels, la
// malla (mundo paralelo) ubica el punto en el voxel vecino; los pasos usan el
// voxel donde ocurrio el paso. NaN si no hay malla.
G4double EventStatsRun::StepVsMeshDifference() const
{
  if (!fMeshSeen) return std::numeric_limits<G4double>::quiet_NaN();
  G4double steps = 0.;
  for (G4double e : fLet) steps += e;
  return fMeshEnergy > 0. || steps > 0. ? std::abs(steps - fMeshEnergy) / std::max(steps, fMeshEnergy) : 0.;
}

void EventStatsRun::WriteLet() const
{
  std::ofstream out(fConfig.letOutput);
  if (!out) Fail("No se pudo escribir " + fConfig.letOutput);
  // Control del LET con particulas de referencia: comparar con PSTAR (NIST),
  // poder de frenado electronico en agua: 260.8, 45.67 y 7.289 MeV cm2/g a
  // 1, 10 y 100 MeV (26.08, 4.567 y 0.7289 keV/um).
  LetTable table;
  const auto& proton = table.Of(G4Proton::Definition());
  const auto& alpha = table.Of(G4Alpha::Definition());
  out << std::setprecision(10)
      << "# EventStats LET v1: energia de cada organo (J, corrida entera) por bin de LET no restringido en agua.\n"
      << "# Bin sin LET (let_lo = let_hi = nan): particulas neutras o sin poder de frenado, con Q = 1.\n"
      << "# let_check_keV_um proton_1MeV " << proton.Let(1.) << " proton_10MeV " << proton.Let(10.)
      << " proton_100MeV " << proton.Let(100.) << " alpha_40MeV " << alpha.Let(40.) << "\n"
      << "# q_check L=5 " << QualityFactorICRP60(5.) << " L=50 " << QualityFactorICRP60(50.) << " L=400 "
      << QualityFactorICRP60(400.) << "\n"
      << "organ\tlet_lo_keV_um\tlet_hi_keV_um\tedep_J\n" << std::setprecision(17);
  for (G4int organ = 0; organ < fTables->nOrgans; ++organ)
    for (G4int slot = 0; slot < kLetSlots; ++slot) {
      const G4double e = fLet[static_cast<std::size_t>(organ) * kLetSlots + slot];
      if (e == 0.) continue;
      out << organ << '\t';
      if (slot == 0) out << "nan\tnan";
      else if (slot == 1) out << 0 << '\t' << kLetLow;
      else if (slot == kLetSlots - 1) out << kLetHigh << "\tinf";
      else out << LetEdge(slot - 2) << '\t' << LetEdge(slot - 1);
      out << '\t' << e << '\n';
    }
}

void EventStatsRun::WriteOrigin() const
{
  std::ofstream out(fConfig.originOutput);
  if (!out) Fail("No se pudo escribir " + fConfig.originOutput);
  out << std::setprecision(17)
      << "# EventStats origen v1 (R3/R4): energia de cada organo (J, corrida entera) por origen y por tipo\n"
      << "# de particula que deposita; edep_Q_J, ponderada con Q(L). Origen: donde nacio lo que llevo la\n"
      << "# energia al fantoma (una traza que nace en el fantoma hereda el de su madre); bobinas = todo\n"
      << "# volumen que no es nave ni fantoma.\n"
      << "organ\torigen\tparticula\tedep_J\tedep_Q_J\n";
  for (G4int organ = 0; organ < fTables->nOrgans; ++organ)
    for (G4int origin = 0; origin < kOrigins; ++origin)
      for (G4int kind = 0; kind < kClasses; ++kind) {
        const std::size_t k = ((static_cast<std::size_t>(organ) * kOrigins + origin) * kClasses + kind) * 2;
        if (fOrigin[k] == 0.) continue;
        out << organ << '\t' << kOriginNames[origin] << '\t' << kClassNames[kind] << '\t' << fOrigin[k] << '\t'
            << fOrigin[k + 1] << '\n';
      }
}

EventStatsRunAction::EventStatsRunAction()
{
  fMessenger = new G4GenericMessenger(this, "/eventStats/", "Scorer por evento (R1)");
  fMessenger->DeclareProperty("enable", fConfig.enabled, "Activa el scorer por evento");
  fMessenger->DeclareProperty("phantomSex", fConfig.sex, "male | female").SetCandidates("male female");
  fMessenger->DeclareProperty("phantomSection", fConfig.section, "head | trunk | full")
    .SetCandidates("head trunk full");
  fMessenger->DeclareProperty("collection", fConfig.collection, "Coleccion <malla>/<cantidad>");
  fMessenger->DeclareProperty("categoryFile", fConfig.categoryFile,
                              "Archivo <categoria> <organ_id> <peso>");
  fMessenger->DeclareProperty("output", fConfig.output, "Archivo TSV de salida");
  fMessenger->DeclareProperty("perEventFile", fConfig.perEventFile,
                              "Archivo con los totales por evento de las categorias (R12)");
  fMessenger->DeclareProperty("letOutput", fConfig.letOutput,
                              "Archivo TSV con la energia de cada organo en bins de LET (R2)");
  fMessenger->DeclareProperty("originOutput", fConfig.originOutput,
                              "Archivo TSV con la energia de cada organo por origen y particula (R3/R4)");
  fMessenger->DeclareMethod("checkpoints", &EventStatsRunAction::SetCheckpoints,
                            "Lista de M acumulados separados por comas (p. ej. 2500,5000,10000)");
}

EventStatsRunAction::~EventStatsRunAction() { delete fMessenger; }

void EventStatsRunAction::SetCheckpoints(G4String value)
{
  // Separados por comas: el mensajero solo entrega el primer token de un
  // argumento con espacios.
  fConfig.checkpoints.clear();
  std::replace(value.begin(), value.end(), ',', ' ');
  std::istringstream fields(value);
  G4int m = 0;
  while (fields >> m) {
    if (m <= 0) Fail("Checkpoint no positivo: " + value);
    fConfig.checkpoints.push_back(m);
  }
}

G4Run* EventStatsRunAction::GenerateRun()
{
  if (!fConfig.enabled) return new G4Run;
  return new EventStatsRun(fConfig);
}

void EventStatsRunAction::EndOfRunAction(const G4Run* run)
{
  if (!fConfig.enabled || !IsMaster()) return;
  static_cast<const EventStatsRun*>(run)->Write();
  G4cout << "EventStats: " << run->GetNumberOfEvent() << " eventos -> " << fConfig.output << G4endl;
}
