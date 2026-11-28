#pragma once
#include "G4UImessenger.hh"
#include "globals.hh"

class ICRP110PhantomPrimaryGeneratorAction;
class G4UIdirectory;
class G4UIcmdWithAString;
class G4UIcmdWithADouble;
class G4UIcommand;

// /gun/species GCR_H|GCR_He|SEP_p (una sola especie por corrida, ver AGENTS.md)
// /gun/phase max|min (fase del ciclo solar, solo cambia el CSV de GCR/SEP usado)
// /gun/fixedEnergyMeV <val> (bins de produccion, ver energy_bins.py; MeV/amu
// para GCR_H|GCR_He, MeV para SEP_p -- omitir para muestreo continuo)
class ICRP110PhantomGeneratorMessenger : public G4UImessenger {
public:
  explicit ICRP110PhantomGeneratorMessenger(ICRP110PhantomPrimaryGeneratorAction* gen);
  ~ICRP110PhantomGeneratorMessenger() override;
  void SetNewValue(G4UIcommand* command, G4String newValue) override;

private:
  ICRP110PhantomPrimaryGeneratorAction* fGenerator;
  G4UIdirectory* fDir;
  G4UIcmdWithAString* fSpeciesCmd;
  G4UIcmdWithAString* fPhaseCmd;
  G4UIcmdWithADouble* fFixedEnergyCmd;
  G4UIcommand* fEnergyRangeCmd;
  G4UIcmdWithAString* fAngularCmd;
  G4UIcommand* fBiasCmd;
};
