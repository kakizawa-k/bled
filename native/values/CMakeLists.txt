cmake_minimum_required(VERSION 3.20)
# A stand-alone rebuild of the Bled value library needs a working bledc
# and a C17 compiler. The main source build supplies bledc as a target.
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  cmake_policy(SET CMP0091 NEW)
  project(BledValues VERSION 1.0 LANGUAGES C)
  if(NOT IS_ABSOLUTE "${BLED_COMPILER}" OR NOT EXISTS "${BLED_COMPILER}")
    message(FATAL_ERROR "Set BLED_COMPILER to the absolute path of bledc or bledc-direct")
  endif()
  set(values_compiler "${BLED_COMPILER}")
  set(values_dependency "${BLED_COMPILER}")
  set(values_parent "${CMAKE_BINARY_DIR}")
else()
  set(values_compiler "$<TARGET_FILE:bledc>")
  set(values_dependency bledc)
  set(values_parent "${D}")
endif()
if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8 OR CMAKE_CROSSCOMPILING)
  message(FATAL_ERROR "Bled values require a native 64-bit compiler")
endif()
set(base "${CMAKE_CURRENT_SOURCE_DIR}")
set(inc "${CMAKE_CURRENT_BINARY_DIR}/values.inc")
file(GLOB sources CONFIGURE_DEPENDS "${base}/src/*.bled")
add_custom_command(OUTPUT "${inc}"
  COMMAND "${CMAKE_COMMAND}" "-DCOMPILER=${values_compiler}" "-DSOURCES=${base}/src"
    "-DOUTPUT=${inc}" -P "${base}/generate.cmake"
  DEPENDS ${values_dependency} ${sources} "${base}/generate.cmake" VERBATIM)
add_library(bledvalues SHARED entry.c platform.h system.h)
target_include_directories(bledvalues BEFORE PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
set_target_properties(bledvalues PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED ON
  C_EXTENSIONS OFF C_VISIBILITY_PRESET hidden
  LIBRARY_OUTPUT_DIRECTORY "${values_parent}" RUNTIME_OUTPUT_DIRECTORY "${values_parent}"
  ARCHIVE_OUTPUT_DIRECTORY "${values_parent}")
if(WIN32 AND MSVC)
  set_target_properties(bledvalues PROPERTIES OUTPUT_NAME BledValues-1
    MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
  target_link_libraries(bledvalues PRIVATE shell32)
  target_compile_options(bledvalues PRIVATE /utf-8 /bigobj /Brepro /W3 /wd4996)
  target_link_options(bledvalues PRIVATE /STACK:16777216 /INCREMENTAL:NO /Brepro)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
  set_target_properties(bledvalues PROPERTIES OUTPUT_NAME bledvalues1)
  target_compile_options(bledvalues PRIVATE -fstack-protector-strong)
  target_link_options(bledvalues PRIVATE "LINKER:--version-script=${base}/values.map"
     "LINKER:-z,defs,-z,relro,-z,now,-z,noexecstack")
  set_property(TARGET bledvalues APPEND PROPERTY LINK_DEPENDS "${base}/values.map")
else()
  message(FATAL_ERROR "Bled values support MSVC x64 and GCC/Clang Linux x86-64")
endif()

# This library can be linked with a Bled-generated program object. Both
# targets share one translation of the .bled value sources into values.inc.
add_custom_target(bled_values_code DEPENDS "${inc}")
add_dependencies(bledvalues bled_values_code)
add_library(bledvalues_static STATIC entry.c platform.h system.h single.h)
add_dependencies(bledvalues_static bled_values_code)
target_include_directories(bledvalues_static BEFORE PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
target_compile_definitions(bledvalues_static PRIVATE BLED_STATIC)
set_target_properties(bledvalues_static PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED ON C_EXTENSIONS OFF
  POSITION_INDEPENDENT_CODE ON ARCHIVE_OUTPUT_DIRECTORY "${values_parent}/lib")
if(WIN32 AND MSVC)
  set_target_properties(bledvalues_static PROPERTIES OUTPUT_NAME BledValues-1-static
    MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
  target_compile_options(bledvalues_static PRIVATE /utf-8 /bigobj /Brepro /W3 /wd4996)
  target_link_libraries(bledvalues_static PUBLIC shell32)
else()
  set_target_properties(bledvalues_static PROPERTIES OUTPUT_NAME bledvalues1_static)
  target_compile_options(bledvalues_static PRIVATE -fstack-protector-strong)
  target_link_libraries(bledvalues_static PUBLIC m)
endif()
include("${base}/archive.cmake")
bled_release_archive(bledvalues_static "${values_compiler}" "${values_dependency}")
