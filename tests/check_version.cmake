# Проверяет, что `botyarapix --version` совпадает с версией проекта.
# В релизном CI версия проекта берётся из git-тега, поэтому тест ловит
# рассинхрон бинарника и тега (а также устаревший кэш BOTYARAPIX_VERSION).
#
# cmake -DBINARY=<path> -DEXPECTED=<version> -P tests/check_version.cmake

if(NOT DEFINED BINARY OR NOT DEFINED EXPECTED)
    message(FATAL_ERROR "usage: -DBINARY=<botyarapix> -DEXPECTED=<version>")
endif()

execute_process(
    COMMAND "${BINARY}" --version
    OUTPUT_VARIABLE output
    ERROR_VARIABLE err
    RESULT_VARIABLE code
    TIMEOUT 30)

if(NOT code EQUAL 0)
    message(FATAL_ERROR "`--version` failed (exit ${code}): ${err}")
endif()

string(STRIP "${output}" output)
if(NOT output MATCHES "^botyarapix ([0-9]+\\.[0-9]+\\.[0-9]+.*)$")
    message(FATAL_ERROR "unexpected --version output: '${output}'")
endif()
set(actual "${CMAKE_MATCH_1}")

if(NOT actual STREQUAL EXPECTED)
    message(FATAL_ERROR
        "version mismatch: binary reports ${actual}, project expects ${EXPECTED}. "
        "Rebuild in a fresh build dir or pass -DBOTYARAPIX_VERSION=${EXPECTED}.")
endif()

message(STATUS "version ok: ${actual}")
