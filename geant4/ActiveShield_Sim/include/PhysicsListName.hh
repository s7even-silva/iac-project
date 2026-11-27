// Lista de fisica de la corrida: la de produccion (QGSP_INCLXX_HP desde el
// 2026-11-03, plan_piloto.md, P0) o la de la variable de entorno PHYSLIST,
// solo para pruebas de sensibilidad. La usan ICRP110phantoms.cc y la
// procedencia de EventStats (R9).
#ifndef PhysicsListName_h
#define PhysicsListName_h 1

#include "globals.hh"

#include <cstdlib>

inline G4String PhysicsListName()
{
  const char* name = std::getenv("PHYSLIST");
  return name ? name : "QGSP_INCLXX_HP";
}

#endif
