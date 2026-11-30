#include "ICRP110PhantomGeneratorMessenger.hh"
#include "ICRP110PhantomPrimaryGeneratorAction.hh"
#include "G4UIdirectory.hh"
#include "G4UIcmdWithAString.hh"
#include "G4UIcmdWithADouble.hh"
#include "G4UIcommand.hh"
#include "G4UIparameter.hh"
#include "G4SystemOfUnits.hh"

#include <sstream>

ICRP110PhantomGeneratorMessenger::ICRP110PhantomGeneratorMessenger(ICRP110PhantomPrimaryGeneratorAction* gen)
  : fGenerator(gen)
{
  fDir = new G4UIdirectory("/gun/");
  fDir->SetGuidance("Comandos del generador de eventos GCR/SEP (una especie por corrida).");

  fSpeciesCmd = new G4UIcmdWithAString("/gun/species", this);
  fSpeciesCmd->SetGuidance("Especie primaria de la corrida: GCR_H|GCR_He|SEP_p; GCR_Li ... GCR_Ni, "
      "iones del GCR de Z = 3 a 28 (un isotopo por Z, el de DDCC; energia por nucleon, fija o del "
      "espectro data/gcr_Z<Z>_solar<fase>.csv); o geantino (sin interacciones, para medir la "
      "fluencia de la fuente en la geometria real: test T2).");
  fSpeciesCmd->SetParameterName("species", false);
  fSpeciesCmd->SetCandidates(ICRP110PhantomPrimaryGeneratorAction::SpeciesCandidates());

  fPhaseCmd = new G4UIcmdWithAString("/gun/phase", this);
  fPhaseCmd->SetGuidance("Fase del ciclo solar: max|min.");
  fPhaseCmd->SetParameterName("phase", false);
  fPhaseCmd->SetCandidates("max min");

  fFixedEnergyCmd = new G4UIcmdWithADouble("/gun/fixedEnergyMeV", this);
  fFixedEnergyCmd->SetGuidance("Bins de produccion (ver scripts/energy_bins.py): fija la energia de "
      "TODOS los primarios de la corrida (MeV/amu para GCR_H|GCR_He y los iones, MeV para SEP_p), en vez de "
      "muestrear el espectro continuo. Omitir para mantener el muestreo continuo (default).");
  fFixedEnergyCmd->SetParameterName("energyMeV", false);

  fEnergyRangeCmd = new G4UIcommand("/gun/energyRangeMeV", this);
  fEnergyRangeCmd->SetGuidance("Estrato de energia (R8, referencia de P4): cada primario muestrea su "
      "energia del espectro de la especie y fase, restringido a [low, high] (MeV/n para GCR_H|GCR_He y los iones, "
      "MeV para SEP_p). Excluyente con /gun/fixedEnergyMeV.");
  for (const char* name : {"low", "high"}) {
    auto* parameter = new G4UIparameter(name, 'd', false);
    parameter->SetParameterRange((G4String(name) + " >= 0.").c_str());
    fEnergyRangeCmd->SetParameter(parameter);
  }

  fAngularCmd = new G4UIcmdWithAString("/gun/angularDistribution", this);
  fAngularCmd->SetGuidance("radial (default historico: todos los primarios apuntan al origen) | "
      "cosine (ley coseno; la unica compatible con el peso pi*R^2*flujo).");
  fAngularCmd->SetParameterName("mode", false);
  fAngularCmd->SetCandidates("radial cosine");

  fBiasCmd = new G4UIcommand("/gun/biasSphere", this);
  fBiasCmd->SetGuidance("Sesgo de la fuente (R5, P5): una fraccion 1 - alfa de los primarios apunta, "
      "uniforme en angulo solido, a una esfera de radio r (m) centrada en el fantoma; el resto sigue "
      "la ley coseno. Cada primario lleva el peso p_coseno/p_mezcla (<= 1/alfa), que deja insesgada "
      "la estimacion con o sin campo. Necesita /gun/angularDistribution cosine. Sin este comando, "
      "sin sesgo.");
  auto* radius = new G4UIparameter("r", 'd', false);
  radius->SetParameterRange("r > 0.");
  fBiasCmd->SetParameter(radius);
  auto* alpha = new G4UIparameter("alfa", 'd', false);
  alpha->SetParameterRange("alfa > 0. && alfa <= 1.");
  fBiasCmd->SetParameter(alpha);
}

ICRP110PhantomGeneratorMessenger::~ICRP110PhantomGeneratorMessenger()
{
  delete fSpeciesCmd;
  delete fPhaseCmd;
  delete fFixedEnergyCmd;
  delete fEnergyRangeCmd;
  delete fAngularCmd;
  delete fBiasCmd;
  delete fDir;
}

void ICRP110PhantomGeneratorMessenger::SetNewValue(G4UIcommand* command, G4String newValue)
{
  if (command == fSpeciesCmd) fGenerator->SetSpecies(newValue);
  else if (command == fPhaseCmd) fGenerator->SetPhase(newValue);
  else if (command == fFixedEnergyCmd) fGenerator->SetFixedEnergy(fFixedEnergyCmd->GetNewDoubleValue(newValue));
  else if (command == fAngularCmd) fGenerator->SetAngularDistribution(newValue);
  else if (command == fBiasCmd) {
    std::istringstream values(newValue);
    G4double radius = 0., alpha = 1.;
    values >> radius >> alpha;
    fGenerator->SetBias(radius * m, alpha);
  }
  else if (command == fEnergyRangeCmd) {
    std::istringstream values(newValue);
    G4double low = 0., high = 0.;
    values >> low >> high;
    if (!(low < high))
      G4Exception("ICRP110PhantomGeneratorMessenger", "EnergyRange", FatalException,
                  "/gun/energyRangeMeV: low tiene que ser menor que high");
    fGenerator->SetEnergyRange(low, high);
  }
}
