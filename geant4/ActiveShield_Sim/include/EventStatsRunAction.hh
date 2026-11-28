// Scorer por evento (requisito R1 de plan_barrido.md, con R12, R2 y los
// diagnosticos de P3): suma el deposito de cada evento por organo y por
// categoria, y acumula S1/S2 con esos totales. N es el numero de eventos
// (= primarios, uno por evento), incluidos los que no depositan nada.
//
// La energia sale de los pasos dentro de los voxels del fantoma
// (EventStatsSteppingAction), con el organo del voxel donde ocurre el paso:
// no depende de una malla de scoring alineada con el fantoma, y vale igual
// para AM y AF (R10). Hasta el 2026-11-26 salia de la malla PhantomMesh /
// energyDeposit; si esa malla existe, su energia total se compara con la de
// los pasos (step_vs_mesh_rel_diff). No cambia lo que escribe
// ICRP110UserScoreWriter.
//
// R2 (2026-11-26): ademas, la energia ponderada con el Q(L) de ICRP 60, con el
// LET no restringido en agua de la particula que deposita, en filas organ_Q y
// category_Q, y la energia de cada organo en bins de LET (letOutput), para
// aplicar otras funciones de calidad despues.
#ifndef EventStatsRunAction_h
#define EventStatsRunAction_h 1

#include "G4Run.hh"
#include "G4UserRunAction.hh"
#include "G4UserSteppingAction.hh"
#include "G4UserTrackingAction.hh"
#include "globals.hh"

#include <limits>
#include <memory>
#include <unordered_map>
#include <vector>

class G4GenericMessenger;
class G4LogicalVolume;
class G4Step;
class G4Track;
class LetTable;

// Configuracion fijada por comandos /eventStats/* (difundidos a los hilos).
struct EventStatsConfig {
  G4bool enabled = false;
  G4String sex = "male";
  G4String section = "full";
  G4String collection = "PhantomMesh/energyDeposit";
  G4String categoryFile;   // lineas: <categoria> <organ_id> <peso>
  G4String output = "EventStats.tsv";
  G4String perEventFile;   // R12: totales por evento de las categorias
  G4String letOutput = "EventStatsLET.tsv";  // R2: energia por organo en bins de LET
  G4String originOutput = "EventStatsOrigen.tsv";  // R3/R4: por particula y por origen
  std::vector<G4int> checkpoints;  // M acumulados (event_id < M)
};

// Tablas de solo lectura compartidas entre hilos: organo de cada voxel de
// la malla y pesos de categoria.
struct EventStatsTables {
  G4int nx = 0, ny = 0, nz = 0;
  std::vector<G4int> organOfMeshIndex;  // indice de malla -> organ_id
  G4int nOrgans = 0;
  std::vector<G4String> categoryNames;
  // organ_id -> lista (categoria, peso)
  std::vector<std::vector<std::pair<G4int, G4double>>> categoriesOfOrgan;
};

struct EventStatsAccumulator {
  G4double nEvents = 0;
  std::vector<G4double> s1, s2, s3, s4, maxValue;  // s3/s4: para la VOV
  // Suma por evento de (energia depositada)·(energia ponderada con Q) del
  // organo o categoria: la covarianza que pide el SE de H/D (R2).
  std::vector<G4double> sdq;
  std::vector<G4double> nNonZero;
  std::vector<G4long> maxEvent;
  void Resize(std::size_t n);
  void Add(std::size_t i, G4double value, G4long eventId);
  void Merge(const EventStatsAccumulator& other);
};

class EventStatsRun : public G4Run {
 public:
  EventStatsRun(const EventStatsConfig& config);
  ~EventStatsRun() override;
  void RecordEvent(const G4Event* event) override;
  void Merge(const G4Run* run) override;
  void Write() const;
  // Cada paso: trazas cortadas (R6) y energia en los voxels del fantoma (R2).
  void AddStep(const G4Step* step);
  // Cada traza al empezar: su origen (R4), heredado si nace en el fantoma, y
  // su peso (R5).
  void StartTrack(const G4Track* track);
  // La corrida con EventStats de este hilo, o nullptr si no esta activo.
  static EventStatsRun* Current();

 private:
  std::size_t SegmentOf(G4long eventId) const;
  // Suma el buffer por organo del evento (organos en fTouched) en sus
  // acumuladores y en el buffer de categorias; deja el de organos en cero.
  // Devuelve si toco alguna categoria.
  G4bool Accumulate(std::vector<G4double>& perOrgan, EventStatsAccumulator& organs,
                    std::vector<G4double>& perCategory, G4long eventId);
  void WriteLet() const;
  void WriteOrigin() const;
  G4int RegionOf(const G4LogicalVolume* volume);
  G4double StepVsMeshDifference() const;
  G4String Geometry() const;  // R9: ICRP110PhantomConstruction::Describe
  EventStatsConfig fConfig;
  std::shared_ptr<const EventStatsTables> fTables;
  G4int fCollectionId = -2;  // -2: sin buscar; -1: no hay malla
  G4double fMeshEnergy = 0.;  // energia de la malla en toda la corrida (J)
  G4bool fMeshSeen = false;
  // Un acumulador por tramo de checkpoints: [0,M1), [M1,M2), ..., [Mk,inf).
  // *Q: energia ponderada con Q(L) (R2).
  std::vector<EventStatsAccumulator> fOrgans, fCategories, fOrgansQ, fCategoriesQ;
  // Buffers por evento: energia y energia ponderada con Q por organo
  // (organos tocados en fTouched) y por categoria.
  std::vector<G4double> fEventOrgan, fEventOrganQ, fEventCategory, fEventCategoryQ;
  std::vector<G4int> fTouched;
  // Organo x bin de LET: energia de los pasos en J (corrida entera).
  std::vector<G4double> fLet;
  // R3/R4: organo x origen x tipo de particula x (energia, energia con Q), en J.
  std::vector<G4double> fOrigin;
  std::unordered_map<G4int, G4int> fOriginOfTrack;  // del evento en curso
  std::unordered_map<const G4LogicalVolume*, G4int> fRegionOfVolume;
  const G4LogicalVolume* fVoxelVolume = nullptr;
  G4String fSource;  // R9: el generador de los hilos (el maestro no tiene)
  std::unique_ptr<LetTable> fLetTable;
  std::vector<std::pair<G4long, std::vector<G4double>>> fPerEvent;
  G4double fTruncatedTracks = 0, fTruncatedPrimaries = 0, fTruncatedEnergy = 0;
  // R5: pesos de los primarios (suma, suma de cuadrados, minimo y maximo) y
  // trazas que nacen con un peso distinto del de su primario (deberian ser 0).
  G4double fWeightSum = 0, fWeightSum2 = 0, fWeightMin = std::numeric_limits<G4double>::infinity(),
           fWeightMax = 0, fForeignWeightTracks = 0;
  G4double fEventWeight = 1.;  // peso del primario del evento en curso
};

// Pasa cada paso a la corrida con EventStats de su hilo: cuenta las trazas
// que mata G4UserSpecialCuts (limite de longitud de MagnetEnvelope) y la
// energia ponderada con Q(L) en el fantoma. Sin EventStats activo no hace nada.
class EventStatsSteppingAction : public G4UserSteppingAction {
 public:
  void UserSteppingAction(const G4Step* step) override;
};

// Anota el origen de cada traza al empezar (R4). Sin EventStats activo no hace nada.
class EventStatsTrackingAction : public G4UserTrackingAction {
 public:
  void PreUserTrackingAction(const G4Track* track) override;
};

class EventStatsRunAction : public G4UserRunAction {
 public:
  EventStatsRunAction();
  ~EventStatsRunAction() override;
  G4Run* GenerateRun() override;
  void EndOfRunAction(const G4Run* run) override;

 private:
  void SetCheckpoints(G4String value);
  EventStatsConfig fConfig;
  G4String fCheckpointsText;
  G4GenericMessenger* fMessenger;
};

#endif
