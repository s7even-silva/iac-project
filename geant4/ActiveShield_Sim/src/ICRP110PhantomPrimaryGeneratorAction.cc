//
// ********************************************************************
// * License and Disclaimer                                           *
// *                                                                  *
// * The  Geant4 software  is  copyright of the Copyright Holders  of *
// * the Geant4 Collaboration.  It is provided  under  the terms  and *
// * conditions of the Geant4 Software License,  included in the file *
// * LICENSE and available at  http://cern.ch/geant4/license .  These *
// * include a list of copyright holders.                             *
// *                                                                  *
// * Neither the authors of this software system, nor their employing *
// * institutes,nor the agencies providing financial support for this *
// * work  make  any representation or  warranty, express or implied, *
// * regarding  this  software system or assume any liability for its *
// * use.  Please see the license in the file  LICENSE  and URL above *
// * for the full disclaimer and the limitation of liability.         *
// *                                                                  *
// * This  code  implementation is the result of  the  scientific and *
// * technical work of the GEANT4 collaboration.                      *
// * By using,  copying,  modifying or  distributing the software (or *
// * any work based  on the software)  you  agree  to acknowledge its *
// * use  in  resulting  scientific  publications,  and indicate your *
// * acceptance of all terms of the Geant4 Software license.          *
// ********************************************************************
//
// Rewritten (2026-09-10) -- see header for context.
//
#include "ICRP110PhantomPrimaryGeneratorAction.hh"
#include "ICRP110PhantomGeneratorMessenger.hh"
#include "SpectrumSampler.hh"
#include "ICRP110PhantomConstruction.hh"

#include "G4Event.hh"
#include "G4ParticleTable.hh"
#include "G4ParticleDefinition.hh"
#include "G4IonTable.hh"
#include "G4SystemOfUnits.hh"
#include "Randomize.hh"
#include <sstream>
#include <string>
#include "G4RunManager.hh"

namespace {
// Iones del GCR: un isotopo por Z, el de DDCC (scripts/especies.py, IONS).
struct Ion { const char* symbol; G4int Z, A; };
const Ion kIons[] = {
  {"Li", 3, 7},   {"Be", 4, 9},   {"B", 5, 11},   {"C", 6, 12},   {"N", 7, 14},   {"O", 8, 16},
  {"F", 9, 19},   {"Ne", 10, 20}, {"Na", 11, 23}, {"Mg", 12, 24}, {"Al", 13, 27}, {"Si", 14, 28},
  {"P", 15, 31},  {"S", 16, 32},  {"Cl", 17, 35}, {"Ar", 18, 40}, {"K", 19, 39},  {"Ca", 20, 40},
  {"Sc", 21, 45}, {"Ti", 22, 48}, {"V", 23, 51},  {"Cr", 24, 52}, {"Mn", 25, 55}, {"Fe", 26, 56},
  {"Co", 27, 59}, {"Ni", 28, 59}};

const Ion* FindIon(const G4String& species)
{
  for (const auto& ion : kIons)
    if (species == G4String("GCR_") + ion.symbol) return &ion;
  return nullptr;
}
}  // namespace

G4String ICRP110PhantomPrimaryGeneratorAction::SpeciesCandidates()
{
  G4String out = "GCR_H GCR_He SEP_p geantino";
  for (const auto& ion : kIons) out += G4String(" GCR_") + ion.symbol;
  return out;
}

SpectrumSampler* ICRP110PhantomPrimaryGeneratorAction::IonSampler(G4int Z)
{
  const G4String file = "data/gcr_Z" + std::to_string(Z) + "_solar" + fPhase + ".csv";
  auto& sampler = fIonSamplers[file];
  if (!sampler) sampler = new SpectrumSampler(file);
  if (!sampler->IsValid())
    G4Exception("ICRP110PhantomPrimaryGeneratorAction", "NoSpectrum", FatalException,
                (file + " no existe o no tiene datos: hasta exportar el espectro del ion "
                        "(docs/checklist_espectros_reales.md), solo /gun/fixedEnergyMeV").c_str());
  return sampler;
}

ICRP110PhantomPrimaryGeneratorAction::ICRP110PhantomPrimaryGeneratorAction()
{
  fGun = new G4ParticleGun(1);

  fGCR_H_max  = new SpectrumSampler("data/gcr_proton_solarmax.csv");
  fGCR_H_min  = new SpectrumSampler("data/gcr_proton_solarmin.csv");
  fGCR_He_max = new SpectrumSampler("data/gcr_alpha_solarmax.csv");
  fGCR_He_min = new SpectrumSampler("data/gcr_alpha_solarmin.csv");
  fSEP_p_max  = new SpectrumSampler("data/sep_proton_solarmax.csv");
  fSEP_p_min  = new SpectrumSampler("data/sep_proton_solarmin.csv");

  fMessenger = new ICRP110PhantomGeneratorMessenger(this);
}

ICRP110PhantomPrimaryGeneratorAction::~ICRP110PhantomPrimaryGeneratorAction()
{
  delete fGun;
  delete fGCR_H_max;
  delete fGCR_H_min;
  delete fGCR_He_max;
  delete fGCR_He_min;
  delete fSEP_p_max;
  delete fSEP_p_min;
  for (auto& entry : fIonSamplers) delete entry.second;
  delete fMessenger;
}

void ICRP110PhantomPrimaryGeneratorAction::GeneratePrimaries(G4Event* anEvent)
{
  auto* detector = static_cast<const ICRP110PhantomConstruction*>(
      G4RunManager::GetRunManager()->GetUserDetectorConstruction());
  G4double radius = detector->GetSourceSphereRadius();
  if (radius <= 0.) radius = 6.*m;

  G4ThreeVector pos, dir;
  SampleSourcePoint(pos, dir, radius, fAngular == "cosine");
  // R5/P5: sesgo hacia una esfera centrada en el fantoma, con su peso.
  G4double weight = 1.;
  if (fBias.Active()) {
    if (fAngular != "cosine")
      G4Exception("ICRP110PhantomPrimaryGeneratorAction", "BiasNeedsCosine", FatalException,
                  "/gun/biasSphere necesita /gun/angularDistribution cosine");
    fBias.center = detector->GetPhantomCentre();
    if (!fBias.InsideSource(radius))
      G4Exception("ICRP110PhantomPrimaryGeneratorAction", "BiasOutsideSource", FatalException,
                  "la esfera de /gun/biasSphere tiene que quedar dentro de la esfera fuente");
    weight = fBias.Apply(pos, dir);
  }

  G4ParticleTable* table = G4ParticleTable::GetParticleTable();
  G4IonTable* ionTable = table->GetIonTable();

  G4ParticleDefinition* particle = nullptr;
  SpectrumSampler* sampler = nullptr;
  G4int nucleons = 1;  // la energia de los espectros de GCR es por nucleon
  const G4bool isMin = (fPhase == "min");

  if (fSpecies == "GCR_He") {
    particle = ionTable->GetIon(2, 4, 0.0); // alpha: Z=2, A=4
    sampler = isMin ? fGCR_He_min : fGCR_He_max;
    nucleons = 4;
  } else if (fSpecies == "SEP_p") {
    particle = table->FindParticle("proton");
    sampler = isMin ? fSEP_p_min : fSEP_p_max;
  } else if (const Ion* ion = FindIon(fSpecies)) {
    particle = ionTable->GetIon(ion->Z, ion->A, 0.0);
    nucleons = ion->A;
    if (fFixedEnergy < 0.) sampler = IonSampler(ion->Z);  // con energia fija no hace falta el espectro
  } else if (fSpecies == "geantino") {
    // T2: sin interacciones; la energia (del espectro de GCR_H) no importa.
    particle = table->FindParticle("geantino");
    sampler = isMin ? fGCR_H_min : fGCR_H_max;
  } else { // "GCR_H", default
    particle = table->FindParticle("proton");
    sampler = isMin ? fGCR_H_min : fGCR_H_max;
  }
  if (!particle)
    G4Exception("ICRP110PhantomPrimaryGeneratorAction", "NoParticle", FatalException,
                ("la lista de fisica no define la particula de " + fSpecies).c_str());
  const G4bool ranged = fRangeHigh > fRangeLow;
  if (ranged && fFixedEnergy >= 0.)
    G4Exception("ICRP110PhantomPrimaryGeneratorAction", "EnergyMode", FatalException,
                "/gun/fixedEnergyMeV y /gun/energyRangeMeV son excluyentes");
  const G4double energy = fFixedEnergy >= 0. ? fFixedEnergy
                        : ranged ? sampler->SampleEnergyBetween(fRangeLow, fRangeHigh)
                                 : sampler->SampleEnergy();
  if (energy < 0.)
    G4Exception("ICRP110PhantomPrimaryGeneratorAction", "EnergyRange", FatalException,
                "/gun/energyRangeMeV fuera del espectro de la especie y fase, o sin flujo");
  const G4double kineticEnergy = energy * nucleons * MeV;

  fGun->SetParticleDefinition(particle);
  fGun->SetParticlePosition(pos);
  fGun->SetParticleMomentumDirection(dir);
  fGun->SetParticleEnergy(kineticEnergy);
  fGun->SetParticleWeight(weight);

  fGun->GeneratePrimaryVertex(anEvent);
}

G4double ICRP110PhantomPrimaryGeneratorAction::GetIntegratedFlux() const
{
  const G4bool isMin = (fPhase == "min");
  if (fSpecies == "GCR_H")  return (isMin ? fGCR_H_min  : fGCR_H_max)->GetIntegratedFlux();
  if (fSpecies == "GCR_He") return (isMin ? fGCR_He_min : fGCR_He_max)->GetIntegratedFlux();
  if (fSpecies == "SEP_p")  return (isMin ? fSEP_p_min  : fSEP_p_max)->GetIntegratedFlux();
  return 0.0;
}

G4String ICRP110PhantomPrimaryGeneratorAction::Describe() const
{
  std::ostringstream out;
  out << "especie " << fSpecies << " fase " << fPhase << " angular " << fAngular << " energia ";
  if (fFixedEnergy >= 0.) out << "fija:" << fFixedEnergy;
  else if (fRangeHigh > fRangeLow) out << "rango:" << fRangeLow << "-" << fRangeHigh;
  else out << "espectro";
  out << (fSpecies == "SEP_p" ? " (MeV)" : " (MeV/n)");
  if (fBias.Active()) out << " sesgo esfera_m:" << fBias.radius / m << " alfa:" << fBias.alpha;
  return out.str();
}
