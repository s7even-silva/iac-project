#----------------------------------------------------------------------------
# Setup the project
cmake_minimum_required(VERSION 3.16...3.27)

project(ICRPphantoms)

#----------------------------------------------------------------------------
# Find Geant4 package, activating all available UI and Vis drivers by default
# You can set WITH_GEANT4_UIVIS to OFF via the command line or ccmake/cmake-gui
# to build a batch mode only executable
#
option(WITH_GEANT4_UIVIS "Build example with Geant4 UI and Vis drivers" ON)
if(WITH_GEANT4_UIVIS)
  find_package(Geant4 REQUIRED gdml ui_all vis_all)
else()
  find_package(Geant4 REQUIRED gdml)
endif()

#----------------------------------------------------------------------------
# Setup Geant4 include directories and compile definitions
#
include(${Geant4_USE_FILE})

#----------------------------------------------------------------------------
# Locate sources and headers for this project
#
include_directories(${PROJECT_SOURCE_DIR}/include 
                    ${Geant4_INCLUDE_DIR}
                    ${GDML_INCLUDE_DIR})
file(GLOB sources ${PROJECT_SOURCE_DIR}/src/*.cc)
file(GLOB headers ${PROJECT_SOURCE_DIR}/include/*.hh)

#----------------------------------------------------------------------------
# Add the executable, and link it to the Geant4 libraries
#
add_executable(ICRP110phantoms ICRP110phantoms.cc ${sources} ${headers})
add_executable(ICRP110standalone ICRP110standalone.cc ${sources} ${headers})

target_link_libraries(ICRP110phantoms ${Geant4_LIBRARIES} )
target_link_libraries(ICRP110standalone ${Geant4_LIBRARIES} )

# Procedencia (R9): el commit de git del binario, regenerado en cada build
# (GitCommit.hh solo cambia si cambio el commit).
add_custom_target(git_commit_header
  COMMAND ${CMAKE_COMMAND} -DSOURCE_DIR=${PROJECT_SOURCE_DIR} -DOUTPUT=${PROJECT_BINARY_DIR}/GitCommit.hh
          -P ${PROJECT_SOURCE_DIR}/cmake/GitCommit.cmake
  BYPRODUCTS ${PROJECT_BINARY_DIR}/GitCommit.hh)
foreach(target ICRP110phantoms ICRP110standalone)
  add_dependencies(${target} git_commit_header)
  target_include_directories(${target} PRIVATE ${PROJECT_BINARY_DIR})
endforeach()

include(CTest)
if(BUILD_TESTING)
  add_executable(test_field_map tests/test_field_map.cc src/TabulatedMagneticField.cc)
  target_link_libraries(test_field_map ${Geant4_LIBRARIES})
  add_test(NAME field_map COMMAND test_field_map)
  # R8: muestreo de la energia dentro de un estrato.
  add_executable(test_spectrum_sampler tests/test_spectrum_sampler.cc src/SpectrumSampler.cc)
  target_link_libraries(test_spectrum_sampler ${Geant4_LIBRARIES})
  add_test(NAME spectrum_sampler COMMAND test_spectrum_sampler)
  set_tests_properties(spectrum_sampler PROPERTIES WORKING_DIRECTORY ${PROJECT_BINARY_DIR}
    PASS_REGULAR_EXPRESSION "OK spectrum_sampler")
  # R5/P5: la fuente sesgada da la misma fluencia que la ley coseno.
  add_executable(test_source_bias tests/test_source_bias.cc)
  target_link_libraries(test_source_bias ${Geant4_LIBRARIES})
  add_test(NAME source_bias COMMAND test_source_bias)
  set_tests_properties(source_bias PROPERTIES PASS_REGULAR_EXPRESSION "OK source_bias")
  # The expected outcome is a fatal G4Exception (abort); sh keeps ctest from
  # counting the signal as a failure, so only the message decides.
  add_test(NAME field_map_covers_source
    COMMAND sh -c "$<TARGET_FILE:ICRP110phantoms> field_map_covers_source.mac 2>&1; true")
  set_tests_properties(field_map_covers_source PROPERTIES
    WORKING_DIRECTORY ${PROJECT_SOURCE_DIR}/tests
    PASS_REGULAR_EXPRESSION "Field map must contain the whole source sphere")
  add_test(NAME passive_layers COMMAND ICRP110phantoms ${PROJECT_SOURCE_DIR}/tests/passive_layers.mac)
  set_tests_properties(passive_layers PROPERTIES
    WORKING_DIRECTORY ${PROJECT_BINARY_DIR}
    PASS_REGULAR_EXPRESSION "Passive layer 1: G4_POLYETHYLENE; thickness \\[cm\\]=2"
    FAIL_REGULAR_EXPRESSION "Overlap is detected;G4Exception;COMMAND NOT FOUND")
  # T4/T5 de plan_barrido.md: scorer por evento y unidades del volcado (~1-2 min).
  find_package(Python3 COMPONENTS Interpreter)
  if(Python3_Interpreter_FOUND)
    add_test(NAME event_stats
      COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/scorer_por_evento/test_t4_t5.py
              --build-dir ${PROJECT_BINARY_DIR})
    set_tests_properties(event_stats PROPERTIES PASS_REGULAR_EXPRESSION "OK T4/T5" TIMEOUT 900)
    # T2, T3 y T10 de plan_barrido.md: normalizacion con geantinos, dosis igual en x = 0 y 1 m sin
    # campo, y reproducibilidad (~2 min).
    add_test(NAME source_normalization
      COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/verificacion_fuente/test_t2_t3_t10.py
              --build-dir ${PROJECT_BINARY_DIR})
    set_tests_properties(source_normalization PROPERTIES PASS_REGULAR_EXPRESSION "OK T2/T3/T10" TIMEOUT 900)
    # Iones del GCR (/gun/species GCR_Li ... GCR_Ni): energia fija, estrato y error sin espectro (~1 min).
    add_test(NAME ion_source
      COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/verificacion_fuente/test_iones.py
              --build-dir ${PROJECT_BINARY_DIR})
    set_tests_properties(ion_source PROPERTIES PASS_REGULAR_EXPRESSION "OK ion_source" TIMEOUT 900)
  endif()
endif()

# Depend on data for runtime
add_dependencies(ICRP110phantoms ICRPdata)
add_dependencies(ICRP110standalone ICRPdata)

#----------------------------------------------------------------------------
# Copy all scripts to the build directory, i.e. the directory in which we
# build human_phantom. This is so that we can run the executable directly because it
# relies on these scripts being in the current working directory.
#
set(ICRPphantoms_SCRIPTS
     female.in female_head.in female_trunk.in male.in male_head.in male_trunk.in vis.mac primary.mac ColourMap.dat openGLVis.mac g4views/g4_00.g4view g4views/g4_01.g4view standalone.mac
#    ICRPdata/Data.dat 
#    "ICRPdata/ICRP110_g4dat/AF/*.g4dat"
#    "ICRPdata/ICRP110_g4dat/AM/*.g4dat"
  )
 
foreach(_script ${ICRPphantoms_SCRIPTS})
  configure_file(
    ${PROJECT_SOURCE_DIR}/${_script}
    ${PROJECT_BINARY_DIR}/${_script}
    COPYONLY
    )
endforeach()

# OLTARIS GCR/SEP spectra for ICRP110PhantomPrimaryGeneratorAction
# (SpectrumSampler reads "data/<file>.csv" relative to the working
# directory, same convention as GCR_SEP_Sim). The versioned source of
# truth is data/sources/oltaris/*.csv (matches the .gitignore exception
# "geant4/**/data/sources/**/*.csv" -- a bare data/*.csv is NOT versioned,
# same reasoning as GCR_SEP_Sim's data/ vs data/sources/ split, see
# AGENTS.md); this copies those files flat into build/data/ (no "sources/
# oltaris" subdirectory) so the runtime relative path resolves.
file(GLOB ICRPphantoms_OLTARIS_CSV ${PROJECT_SOURCE_DIR}/data/sources/oltaris/*.csv)
file(COPY ${ICRPphantoms_OLTARIS_CSV} DESTINATION ${PROJECT_BINARY_DIR}/data)

#set(ICRPphantoms_DATADIR
#   ICRPdata
#)
        
#file(COPY ${PROJECT_SOURCE_DIR}/${ICRPphantoms_DATADIR} DESTINATION
#     ${PROJECT_BINARY_DIR})

include(ExternalProject)
# From some WSL machines the download from cern.ch stalls with no output and
# no error (2026-10-31). The inactivity timeout turns that into a visible
# failure, and ICRPDATA_URL accepts a local copy of the same 1.5 MB tarball
# (the MD5 is still checked): -DICRPDATA_URL=/path/to/ICRPdata.tar.gz
set(ICRPDATA_URL
  "https://cern.ch/geant4-data/datasets/examples/advanced/ICRP110Phantoms/ICRPdata.tar.gz"
  CACHE STRING "URL or local path of ICRPdata.tar.gz (ICRP110 phantom data)")
ExternalProject_Add(ICRPdata
  SOURCE_DIR ${PROJECT_BINARY_DIR}/ICRPdata
  URL ${ICRPDATA_URL}
  URL_MD5 2aba5409d4e7b7a2f0328e7d3402f187
  INACTIVITY_TIMEOUT 60
  CONFIGURE_COMMAND ""
  BUILD_COMMAND ""
  INSTALL_COMMAND ""
  )

#----------------------------------------------------------------------------
# Add program to the project targets
# (this avoids the need of typing the program name after make)
#
add_custom_target(ICRPphantoms DEPENDS phantom)
add_custom_target(ICRPstandalone DEPENDS phantom)

#----------------------------------------------------------------------------
# Install the executable to 'bin' directory under CMAKE_INSTALL_PREFIX
#
install(TARGETS ICRP110phantoms DESTINATION bin)
install(TARGETS ICRP110standalone DESTINATION bin)
