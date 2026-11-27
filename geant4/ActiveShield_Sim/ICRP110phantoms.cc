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
// Authors: S.Guatelli, Matthew Large and A. Malaroda, University of Wollongong
// 

#include "G4UImanager.hh"
#include "G4UIsession.hh"

#include "G4VisExecutive.hh"
#include "G4UIExecutive.hh"

#include "ICRP110PhantomConstruction.hh"
#include "ICRP110PhantomActionInitialization.hh"
#include "G4ScoringManager.hh"
#include "ICRP110UserScoreWriter.hh"
#include "ICRP110PhantomVisAction.hh"
#include "G4PhysListFactory.hh"
#include "GitCommit.hh"
#include "PhysicsListName.hh"
#include "G4StepLimiterPhysics.hh"
#include "G4RunManagerFactory.hh"

int main(int argc,char** argv)
{
 // Procedencia (R9): los scripts comparan este commit con el del repositorio.
 G4cout << "Git commit: " << ICRP_GIT_COMMIT << G4endl;
 auto* runManager = G4RunManagerFactory::CreateRunManager();
 G4int nThreads = 4;
 runManager->SetNumberOfThreads(nThreads);
  
  // Activate UI-command base scorer
 G4ScoringManager* scorerManager = G4ScoringManager::GetScoringManager();
 scorerManager -> SetVerboseLevel(1);

//====================================================================
// Un-comment this line for user defined score writer
    scorerManager -> SetScoreWriter(new ICRP110UserScoreWriter());
//====================================================================

 // Set mandatory initialization classes
  auto userPhantom = new ICRP110PhantomConstruction();
  runManager -> SetUserInitialization(userPhantom);
  
  // QGSP_INCLXX_HP desde el 2026-11-03, en vez de Shielding: en P0, el QMD
  // de Shielding dio -19% y -31% en helio de 1 y 3 GeV/n frente a ICRP 116,
  // e INCL++ corrige además el protón de 10 GeV (plan_piloto.md, P0). Queda
  // como candidata hasta que P0 completo con ella (P0b) la confirme.
  // PHYSLIST (variable de entorno) la cambia solo para pruebas de
  // sensibilidad; los scripts de los pilotos comprueban en run.log que se
  // usó la de design_parameters.py (PHYSICS_LIST).
  G4PhysListFactory physListFactory;
  const G4String physListName = PhysicsListName();
  auto* physicsList = physListFactory.GetReferencePhysList(physListName);
  if (!physicsList) G4Exception("main", "UnknownPhysList", FatalException, "PHYSLIST no es una lista de referencia");
  G4cout << "Physics list: " << physListName << G4endl;
  // Bug found 2026-09-13: a low-energy charged primary (SEP_p, ~19 keV) ran
  // for 10+ hours instead of seconds -- trapped in the magnetic field inside
  // vacuum MagnetEnvelope (tiny gyroradius, no material to lose energy to).
  // Same fix GCR_SEP_Sim/main.cc already applies for its own trapped-particle
  // risk: register G4StepLimiterPhysics so G4UserLimits::SetUserMaxTrackLength()
  // on MagnetEnvelope (see ICRP110PhantomConstruction.cc) is actually honored.
  physicsList->RegisterPhysics(new G4StepLimiterPhysics());
  runManager -> SetUserInitialization(physicsList);

 // runManager -> SetUserInitialization(new ICRP110PhantomPhysicsList);

  G4VisManager* visManager = new G4VisExecutive;
  visManager->RegisterRunDurationUserVisAction
  ("phantom",new ICRP110PhantomVisAction(userPhantom));
  visManager -> Initialize();
 
  auto actions = new ICRP110PhantomActionInitialization();
  runManager -> SetUserInitialization(actions);

  G4UImanager* UImanager = G4UImanager::GetUIpointer();

  if (argc==1)   // Define UI session for interactive mode.
    {
      G4cout << " UI session starts ..." << G4endl;
      auto ui = new G4UIExecutive(argc, argv);
      UImanager -> ApplyCommand("/control/execute vis.mac");
      ui -> SessionStart();
      delete ui;
    }
  else if (argc==3 && G4String(argv[1])=="--vis")
    // Interactive UI session running a caller-chosen macro instead of the
    // hardcoded vis.mac -- needed for any macro (like a coil-import test)
    // that must run PreInit commands (/spacecraft/...) before /run/initialize
    // and also open a viewer: /vis/open with no explicit driver only works
    // inside an already-instantiated G4UIExecutive session, which plain
    // batch mode (argc==2, below) never creates.
    {
      G4cout << " UI session starts ..." << G4endl;
      auto ui = new G4UIExecutive(argc, argv);
      UImanager -> ApplyCommand(G4String("/control/execute ")+argv[2]);
      ui -> SessionStart();
      delete ui;
    }
  else           // Batch mode
    {
      G4String command = "/control/execute ";
      G4String fileName = argv[1];
      UImanager -> ApplyCommand(command+fileName);
    }

delete visManager;

delete runManager;

return 0;
}
