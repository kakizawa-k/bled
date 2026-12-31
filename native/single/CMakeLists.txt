cmake_minimum_required(VERSION 3.20)
cmake_policy(SET CMP0091 NEW)
project(BledSingle VERSION 1.0 LANGUAGES C)
if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8 OR CMAKE_CROSSCOMPILING OR NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(AMD64|amd64|x86_64|X86_64)$")
  message(FATAL_ERROR "The standalone compiler requires a native x86-64 build")
endif()
get_filename_component(S "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
set(D "${CMAKE_CURRENT_BINARY_DIR}")
include("${S}/bootstrap/data.cmake")
set(base "${CMAKE_CURRENT_SOURCE_DIR}")
include("${S}/values/single.cmake")
file(GLOB modules CONFIGURE_DEPENDS "${S}/src/*.bled")
file(GLOB words CONFIGURE_DEPENDS "${S}/values/src/*.bled")
list(SORT modules)
set(frozen "${base}/seed")
bled_single_program(bled-initial "${frozen}/seed.c" "${frozen}" "${S}/values")
set(generated "${D}/generated")
file(MAKE_DIRECTORY "${generated}")
set(impl "${generated}/values.inc")
set(program "${generated}/program.c")
add_custom_command(OUTPUT "${impl}" "${program}"
  COMMAND "${CMAKE_COMMAND}" "-DDRIVER=$<TARGET_FILE:bled-initial>" "-DDATA=${data_dir}"
    "-DROOT=${S}" "-DGEN=${generated}" -P "${base}/generate.cmake"
  DEPENDS bled-initial ${modules} ${words} ${resource_deps} "${base}/generate.cmake" VERBATIM)
bled_single_program(bledc-one "${program}" "${generated}" "${S}/values")
add_custom_target(check_generation ALL
  COMMAND "$<TARGET_FILE:bledc-one>" selftest
  COMMAND "$<TARGET_FILE:bledc-one>" standalone source --source-dir "${S}/src" --compare "${program}"
  COMMAND "$<TARGET_FILE:bledc-one>" runtime values "${S}/values/src" --compare "${impl}"
  DEPENDS bledc-one VERBATIM)
# Keep this explicit. Editing the translator legitimately changes the seed.
add_custom_target(check_seed
  COMMAND "$<TARGET_FILE:bledc-one>" standalone seed "${S}" --compare "${frozen}"
  DEPENDS check_generation VERBATIM)
include(CTest)
if(BUILD_TESTING)
  foreach(which IN ITEMS selftest source values seed notes tickets)
    add_test(NAME "single-${which}" COMMAND "${CMAKE_COMMAND}" "-DDO=${which}" "-DROOT=${S}"
        "-DGEN=${generated}" "-DDRIVER=$<TARGET_FILE:bledc-one>" -P "${base}/test.cmake")
    set_tests_properties("single-${which}" PROPERTIES TIMEOUT 160)
  endforeach()
endif()
install(TARGETS bledc-one RUNTIME DESTINATION bin)
install(FILES "${S}/NOTICE" "${S}/../LICENSE" DESTINATION .)
install(DIRECTORY "${data_dir}/licenses/" DESTINATION licenses)
install(DIRECTORY "${S}/src/" DESTINATION src FILES_MATCHING PATTERN "*.bled")
install(DIRECTORY "${S}/values/" DESTINATION values FILES_MATCHING PATTERN "*.bled"
  PATTERN "*.h" PATTERN "*.c" PATTERN "*.map" PATTERN "CMakeLists.txt" PATTERN "*.cmake")
install(FILES "${S}/docs/single.md" "${S}/docs/single.ja.md"
  "${S}/docs/faults.md" "${S}/docs/faults.ja.md"
  "${S}/docs/input-units.md" "${S}/docs/input-units.ja.md"
  "${S}/docs/commands.md" "${S}/docs/commands.ja.md"
  "${S}/docs/rate.md" "${S}/docs/rate.ja.md"
  "${S}/docs/compatibility.md" "${S}/docs/compatibility.ja.md" DESTINATION docs)
install(FILES "${S}/tests/notes.cases.json" "${S}/tests/tickets.cases.json"
  "${S}/tests/notes.additional.json" "${S}/tests/tickets.additional.json"
  "${S}/tests/tickets.faults.json" "${S}/tests/fee.js.txt"
  "${S}/tests/http-events.json" "${S}/tests/rate-plan.json" "${S}/tests/rate.json"
  "${S}/tests/reference.json" "${S}/tests/language.bled" "${S}/tests/collection.bled" DESTINATION tests)
foreach(example IN ITEMS notes tickets)
  file(GLOB model CONFIGURE_DEPENDS "${S}/../examples/${example}/*.json" "${S}/../examples/${example}/figures/*.json")
  set(dst "${D}/examples/${example}.bled")
  add_custom_command(OUTPUT "${dst}"
    COMMAND "${CMAKE_COMMAND}" "-DBC=$<TARGET_FILE:bledc-one>" "-DSOURCE=${S}/../examples/${example}" "-DOUTPUT=${dst}"
      -P "${S}/bootstrap/example.cmake"
    DEPENDS bledc-one ${model} "${S}/bootstrap/example.cmake" VERBATIM)
  add_custom_target("single_${example}" ALL DEPENDS "${dst}")
  install(FILES "${dst}" DESTINATION examples)
endforeach()
