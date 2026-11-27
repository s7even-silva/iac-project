# Escribe OUTPUT con el commit de git del codigo fuente (procedencia, R9), con
# "-sucio" si hay cambios sin commitear en archivos versionados. Solo
# reescribe el archivo si cambio, para no recompilar en cada build.
execute_process(COMMAND git -C "${SOURCE_DIR}" rev-parse HEAD
                OUTPUT_VARIABLE commit OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
execute_process(COMMAND git -C "${SOURCE_DIR}" status --porcelain --untracked-files=no
                OUTPUT_VARIABLE dirty OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
if(NOT commit)
  set(commit "desconocido")
elseif(dirty)
  set(commit "${commit}-sucio")
endif()
set(content "#define ICRP_GIT_COMMIT \"${commit}\"\n")
set(old "")
if(EXISTS "${OUTPUT}")
  file(READ "${OUTPUT}" old)
endif()
if(NOT old STREQUAL content)
  file(WRITE "${OUTPUT}" "${content}")
endif()
