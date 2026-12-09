cmake_minimum_required(VERSION 3.16)

set(BOTYARAPIX_VERSION "0.2.2" CACHE STRING "Application version (overridden by release CI)")
project(botyarapix
    VERSION ${BOTYARAPIX_VERSION}
    DESCRIPTION "Cross-platform monochrome pixel art generator"
    LANGUAGES CXX)

# ------------------------------------------------------------------ стандарт C++
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

option(BOTYARAPIX_STRICT_WARNINGS "Enable -Wall -Wextra -Wpedantic" ON)

# Ship a self-contained Windows executable without requiring users to install
# the matching MSVC runtime separately.
if(WIN32)
    cmake_policy(SET CMP0091 NEW)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

# --------------------------------------------------------- сторонние зависимости
set(BOTYARAPIX_THIRD_PARTY_DIR "${CMAKE_CURRENT_SOURCE_DIR}/third_party")

# nlohmann/json: сначала пробуем системный пакет, иначе берём single-header из third_party
find_package(nlohmann_json 3.2 QUIET)
if(nlohmann_json_FOUND)
    message(STATUS "botyarapix: using system nlohmann_json ${nlohmann_json_VERSION}")
    set(BOTYARAPIX_JSON_TARGET nlohmann_json::nlohmann_json)
else()
    if(NOT EXISTS "${BOTYARAPIX_THIRD_PARTY_DIR}/nlohmann/json.hpp")
        message(FATAL_ERROR
            "nlohmann/json.hpp not found. Either install nlohmann-json3-dev "
            "or put the single header at ${BOTYARAPIX_THIRD_PARTY_DIR}/nlohmann/json.hpp")
    endif()
    message(STATUS "botyarapix: using bundled nlohmann_json (third_party/)")
    add_library(bp_nlohmann_json INTERFACE)
    target_include_directories(bp_nlohmann_json SYSTEM INTERFACE "${BOTYARAPIX_THIRD_PARTY_DIR}")
    set(BOTYARAPIX_JSON_TARGET bp_nlohmann_json)
endif()

# stb_image_write: header-only, реализация компилируется внутри ImageExporter.cpp
if(NOT EXISTS "${BOTYARAPIX_THIRD_PARTY_DIR}/stb/stb_image_write.h")
    message(FATAL_ERROR "stb_image_write.h not found at ${BOTYARAPIX_THIRD_PARTY_DIR}/stb/")
endif()
add_library(bp_stb INTERFACE)
target_include_directories(bp_stb SYSTEM INTERFACE "${BOTYARAPIX_THIRD_PARTY_DIR}")

# ------------------------------------------------------------------------ цель
add_executable(botyarapix
    src/main.cpp
    src/app/Application.cpp
    src/core/ConfigManager.cpp
    src/core/ImageExporter.cpp
    src/core/PlatformPaths.cpp
    src/core/Terminal.cpp
    src/core/Translator.cpp
    src/core/Utils.cpp
    src/generators/GeneratorRegistry.cpp
    src/generators/RandomGenerator.cpp
    src/generators/SymmetryGenerator.cpp
    src/generators/CellularGenerator.cpp
)

target_include_directories(botyarapix PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")

target_link_libraries(botyarapix PRIVATE ${BOTYARAPIX_JSON_TARGET} bp_stb)

target_compile_definitions(botyarapix PRIVATE
    BOTYARAPIX_VERSION="${PROJECT_VERSION}"
    $<$<CONFIG:Debug>:BOTYARAPIX_DEBUG>
)

if(MSVC)
    target_compile_definitions(botyarapix PRIVATE _CRT_SECURE_NO_WARNINGS NOMINMAX)
    target_compile_options(botyarapix PRIVATE /utf-8)
    if(BOTYARAPIX_STRICT_WARNINGS)
        target_compile_options(botyarapix PRIVATE /W4)
    endif()
else()
    if(BOTYARAPIX_STRICT_WARNINGS)
        target_compile_options(botyarapix PRIVATE -Wall -Wextra -Wpedantic)
    endif()
endif()

# -------------------------------------------------------------------- установка
include(GNUInstallDirs)
install(TARGETS botyarapix RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}")
install(FILES README.md DESTINATION "${CMAKE_INSTALL_DOCDIR}" OPTIONAL)

# --------------------------------------------------------------- ctest (опционально)
enable_testing()
add_test(NAME selftest COMMAND botyarapix --selftest)
add_test(NAME list COMMAND botyarapix --list)

# Версия в бинарнике должна совпадать с версией проекта (в релизе — с git-тегом).
# Ловит устаревший кэш BOTYARAPIX_VERSION и рассинхрон с тегом.
add_test(NAME version
    COMMAND ${CMAKE_COMMAND}
            -DBINARY=$<TARGET_FILE:botyarapix>
            -DEXPECTED=${PROJECT_VERSION}
            -P "${CMAKE_CURRENT_SOURCE_DIR}/tests/check_version.cmake")

# TUI-сценарии: меню в настоящем pty (raw-mode, стрелки, ресайз, Termux).
# Нужен Python 3 и POSIX (pty); на Windows тест просто не регистрируется.
find_program(PYTHON3_EXECUTABLE NAMES python3 python)
if(PYTHON3_EXECUTABLE)
    add_test(NAME release_smoke
        COMMAND ${PYTHON3_EXECUTABLE}
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/release_smoke.py"
                $<TARGET_FILE:botyarapix>)
    if(UNIX)
        add_test(NAME tui
            COMMAND ${PYTHON3_EXECUTABLE}
                    "${CMAKE_CURRENT_SOURCE_DIR}/tests/tui_scenarios.py"
                    --binary $<TARGET_FILE:botyarapix>)
        set_tests_properties(tui PROPERTIES TIMEOUT 300)
    endif()
endif()

message(STATUS "botyarapix ${PROJECT_VERSION}: build type = ${CMAKE_BUILD_TYPE}")
