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
//
// Code developed by:
// S.Guatelli, M. Large and A. Malaroda, University of Wollongong
//
#ifndef ICRP110PhantomConstruction_H
#define ICRP110PhantomConstruction_H 1

#include "ICRP110PhantomMessenger.hh"
#include "G4PSDoseDeposit3D.hh"
#include "G4MultiFunctionalDetector.hh"
#include "G4SDManager.hh"
#include "G4VPrimitiveScorer.hh"
#include "G4VUserDetectorConstruction.hh"
#include "globals.hh"
#include <map>
#include <memory>
#include <vector>
#include <utility>

class G4VPhysicalVolume;
class ICRP110PhantomMaterial_Female;
class ICRP110PhantomMaterial_Male;
class G4Material;
class G4GenericMessenger;
class MagneticFieldMap;

class ICRP110PhantomConstruction : public G4VUserDetectorConstruction
{
  public:
     explicit ICRP110PhantomConstruction();
    ~ICRP110PhantomConstruction();
     G4VPhysicalVolume* Construct()override;
     void ConstructSDandField() override;

     G4VPhysicalVolume* GetMotherVolume() {return fMotherVolume;}
     G4VPhysicalVolume* GetPhantumContainer() {return fPhantomContainer;}
     // Centro de la caja de voxels del fantoma en el mundo (la nave esta en
     // el origen); el sesgo de la fuente (R5) apunta ahi.
     G4ThreeVector GetPhantomCentre() const {return fPhantomContainer->GetTranslation();}

     inline G4int GetNumberVoxelX(){return fNVoxelX;};
     inline G4int GetNumberVoxelY() {return fNVoxelY;};
     inline G4int GetNumberVoxelZ() {return fNVoxelZ;};

     inline G4double GetVoxelHalfDimX(){return fVoxelHalfDimX;};
     inline G4double GetVoxelHalfDimY() {return fVoxelHalfDimY;};
     inline G4double GetVoxelHalfDimZ() {return fVoxelHalfDimZ;};

     void SetPhantomSex(G4String);
     void SetPhantomSection(G4String);
     void AddPassiveLayer(G4String material, G4double thicknessCm);

     // Radio de la esfera fuente que envuelve toda la nave (cilindro), para
     // el muestreo isotropico del generador de primarios: media diagonal del
     // cilindro (shipRadius, shipHalfLength) + casco + margen -- mismo
     // criterio que GCR_SEP_Sim::DetectorConstruction::GetSourceSphereRadius,
     // adaptado de esfera a cilindro. Ver ICRP110PhantomPrimaryGeneratorAction.
     G4double GetSourceSphereRadius() const;
     // Limite de longitud de traza en MagnetEnvelope: el fijado o 3 diametros
     // de la esfera fuente.
     G4double GetEnvelopeMaxTrackLength() const;
     // Procedencia (R9): fantoma, nave, fuente, bobinas y campo de la corrida.
     G4String Describe() const;

 private:
  void ReadPhantomData(const G4String& sex, const G4String& section);
  void ReadPhantomDataFile(const G4String& sex, const G4String& fname, G4int);
  ICRP110PhantomMaterial_Female* fMaterial_Female;
  ICRP110PhantomMaterial_Male* fMaterial_Male;
  ICRP110PhantomMessenger* fMessenger;
  G4GenericMessenger* fSpacecraftMessenger;
  G4String fFieldMapFile;
  G4String fCoilGeometryFile;
  G4double fFieldScale = 1.;
  G4double fWorldHalfSize;
  G4double fHullThickness;
  G4double fShipRadius;
  G4double fShipHalfLength;
  G4double fPhantomPositionCm; // Offset along the ship's cylinder axis (Z; see ICRP110PhantomConstruction.cc)
  G4double fPhantomOffsetX;    // Offset across the ship's XY cross-section (m; see ICRP110PhantomConstruction.cc)
  G4double fPhantomOffsetY;
  G4double fSourceSphereRadius = 0.; // >0: fija el radio de la esfera fuente (/spacecraft/sourceSphereRadius)
  G4double fEnvelopeMaxTrackLength = 0.; // >0: fija el límite de traza en MagnetEnvelope; 0 = 3 diámetros de la esfera
  std::vector<std::pair<G4String, G4double>> fPassiveLayers;
  std::shared_ptr<const MagneticFieldMap> fFieldMap;
 // std::vector<G4Material*> fMaterials;
  G4VPhysicalVolume* fMotherVolume;
  G4VPhysicalVolume* fPhantomContainer;
  G4int fNVoxelX;
  G4int fNVoxelY; 
  G4int fNVoxelZ;
  G4double fVoxelHalfDimX;
  G4double fVoxelHalfDimY;
  G4double fVoxelHalfDimZ;
  G4double fMinX;
  G4double fMaxX;
  G4double fMinY;
  G4double fMaxY;
  G4double fMinZ;
  G4double fMaxZ;
  G4int fNoFiles;
  G4int fNVoxels;
  size_t* fMateIDs; // index of material of each voxel
  G4String fSex;
  G4String fSection;
};
#endif
