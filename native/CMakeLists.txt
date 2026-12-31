cmake_minimum_required(VERSION 3.20)
cmake_policy(SET CMP0091 NEW)
project(bledc VERSION 0.1.0 LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
if(MSVC)
  add_compile_options(/utf-8 /bigobj /permissive- /EHsc /Brepro /W3)
  add_link_options(/STACK:16777216 /INCREMENTAL:NO /Brepro)
endif()
set(S "${CMAKE_CURRENT_SOURCE_DIR}")
set(D "${CMAKE_CURRENT_BINARY_DIR}")
include("${S}/bootstrap/data.cmake")
add_library(host OBJECT host/host.cpp)
target_include_directories(host PUBLIC "${S}/host")
add_executable(seed bootstrap/seed.cpp)
target_link_libraries(seed PRIVATE host)
set(front "${S}/src/tool.bled")
set(boot_data "${S}/src/resource.bled" "${S}/bootstrap/noassets.bled")
set(seed_src ${boot_data} "${front}" "${S}/src/core.bled" "${S}/src/cpp.bled" "${S}/src/bto.bled" "${S}/src/spelling.bled" "${S}/bootstrap/first.bled")
file(GLOB modules CONFIGURE_DEPENDS "${S}/src/*.bled")
list(SORT modules)
function(translate next compiler)
  set(inputs "${ARGN}")
  # Let Bled enumerate the complete source directory. Passing every absolute
  # file name to MSBuild can exceed the Windows command line limit.
  set(translator_inputs "${inputs}")
  if(next STREQUAL "stage2" OR next STREQUAL "stage3")
    set(translator_inputs "--source-dir;${S}/src")
  endif()
  set(data_flags "")
  set(data_files "")
  if(next STREQUAL "stage2")
    set(data_flags "-DDATA_DIR=${data_dir}")
    set(data_files ${resource_deps})
  endif()
  add_custom_command(OUTPUT "${D}/${next}.cpp"
    COMMAND "${CMAKE_COMMAND}" "-DTRANSLATOR=$<TARGET_FILE:${compiler}>" ${data_flags} "-DINPUTS=${translator_inputs}" "-DOUTPUT=${D}/${next}.cpp" -P "${S}/bootstrap/translate.cmake"
    DEPENDS ${compiler} ${inputs} ${data_files} "${S}/bootstrap/translate.cmake"
    VERBATIM)
endfunction()
translate(stage1 seed ${seed_src})
add_executable(stage1 "${D}/stage1.cpp")
target_link_libraries(stage1 PRIVATE host)
translate(stage2 stage1 ${modules})
# Keep GCC's memory bounded as the compiler grows. Both bootstrap stages
# still produce the same entire stage2.cpp and stage3.cpp for comparison.
set(default_units OFF)
if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
  set(default_units ON)
endif()
option(BLED_SPLIT_CPP "Compile the large second-stage C++ output in six units" ${default_units})
if(BLED_SPLIT_CPP)
  translate(divider stage1 "${S}/bootstrap/partition.bled")
  add_executable(bled-divider "${D}/divider.cpp")
  target_link_libraries(bled-divider PRIVATE host)
  set(units "")
  foreach(i RANGE 0 5)
    list(APPEND units "${D}/part${i}.cpp")
  endforeach()
  add_custom_command(OUTPUT ${units}
    COMMAND "${CMAKE_COMMAND}" "-DSPLIT=$<TARGET_FILE:bled-divider>"
      "-DSOURCE=${D}/stage2.cpp" "-DDIR=${D}" -P "${S}/bootstrap/partition.cmake"
    DEPENDS bled-divider "${D}/stage2.cpp" "${S}/bootstrap/partition.cmake" VERBATIM)
  add_executable(bledc ${units})
else()
  add_executable(bledc "${D}/stage2.cpp")
endif()
target_link_libraries(bledc PRIVATE host)
translate(stage3 bledc ${modules})
add_custom_target(fixed_point ALL
  COMMAND "${CMAKE_COMMAND}" -E compare_files "${D}/stage2.cpp" "${D}/stage3.cpp"
  COMMAND "${CMAKE_COMMAND}" -E echo "Bled self-translation: identical stage 2 and stage 3"
  DEPENDS "${D}/stage3.cpp" "${D}/stage2.cpp" VERBATIM)
install(TARGETS bledc RUNTIME DESTINATION bin)

# The portable path needs a C++ compiler only during bootstrapping. Once built,
# the VM and the compiler image alone can process all the tool sources again.
add_executable(bledvm host/bto_vm.cpp)
target_link_libraries(bledvm PRIVATE host)
set(gen "${S}/bootstrap/translate.cmake")
set(image "${D}/bledc.bto")
add_custom_command(OUTPUT "${image}"
  COMMAND "${CMAKE_COMMAND}" "-DTRANSLATOR=$<TARGET_FILE:stage1>" -DMODE=build-tool "-DDATA_DIR=${data_dir}" "-DINPUTS=--source-dir;${S}/src" "-DOUTPUT=${image}" -P "${gen}"
  DEPENDS stage1 ${modules} ${resource_deps} "${gen}" VERBATIM)
add_custom_target(tool_image DEPENDS "${image}")
add_custom_command(OUTPUT "${D}/stage3.bto" "${D}/portable.cpp"
  COMMAND "$<TARGET_FILE:bledvm>" --check "${image}"
  COMMAND "${CMAKE_COMMAND}" "-DTRANSLATOR=$<TARGET_FILE:bledvm>" "-DPROGRAM=${image}" -DMODE=build-tool "-DINPUTS=--source-dir;${S}/src" "-DOUTPUT=${D}/stage3.bto" -P "${gen}"
  COMMAND "${CMAKE_COMMAND}" "-DTRANSLATOR=$<TARGET_FILE:bledvm>" "-DPROGRAM=${D}/stage3.bto" -DMODE=tool "-DINPUTS=--source-dir;${S}/src" "-DOUTPUT=${D}/portable.cpp" -P "${gen}"
  DEPENDS bledvm tool_image "${image}" ${modules} "${gen}" VERBATIM)
add_custom_target(portable ALL
  COMMAND "${CMAKE_COMMAND}" -E compare_files "${image}" "${D}/stage3.bto"
  COMMAND "${CMAKE_COMMAND}" -E compare_files "${D}/stage2.cpp" "${D}/portable.cpp"
  COMMAND "${CMAKE_COMMAND}" -E echo "Bled portable bootstrap: identical BTO1 and C++ output"
  DEPENDS "${D}/stage3.bto" "${D}/portable.cpp" fixed_point VERBATIM)
install(TARGETS bledvm RUNTIME DESTINATION bin)
install(FILES "${image}" DESTINATION bin)
install(FILES "${S}/NOTICE" "${S}/licenses/Blood-MIT.txt" "${S}/../LICENSE" DESTINATION licenses)
install(FILES "${S}/../NOTICE" DESTINATION licenses RENAME Bled-NOTICE)

# Standalone reference implementation, written entirely in Bled.
set(runner_inputs "")
foreach(part core json values tool_image tool_verify tool_review tool_link tool_execute tool_files tool_commands)
  list(APPEND runner_inputs "${S}/src/${part}.bled")
endforeach()
list(APPEND runner_inputs "${S}/tools/bled-tool.bled")
set(runner "${D}/bled-tool.bto")
add_custom_command(OUTPUT "${runner}"
  COMMAND "${CMAKE_COMMAND}" "-DTRANSLATOR=$<TARGET_FILE:stage1>" -DMODE=build-tool "-DINPUTS=${runner_inputs}" "-DOUTPUT=${runner}" -P "${gen}"
  COMMAND "$<TARGET_FILE:bledvm>" --check "${runner}"
  DEPENDS stage1 bledvm ${runner_inputs} "${gen}" VERBATIM)
add_custom_target(reference_tool ALL DEPENDS "${runner}")
install(FILES "${runner}" DESTINATION bin)
install(FILES "${S}/tools/bled-tool.bled" DESTINATION tools)

# These libraries provide values and I/O. Bled builds the entire native
# control flow. No external linker is involved in compiling a Bled tool.
set(direct_suites "")
set(direct_target "")
if(WIN32 AND MSVC AND CMAKE_SIZEOF_VOID_P EQUAL 8 AND NOT CMAKE_CROSSCOMPILING
   AND NOT CMAKE_GENERATOR_PLATFORM MATCHES "ARM" AND NOT CMAKE_SYSTEM_PROCESSOR MATCHES "ARM")
  set(direct_target win64)
  set(values_name "BledValues-1.dll")
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_SIZEOF_VOID_P EQUAL 8 AND NOT CMAKE_CROSSCOMPILING
       AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|amd64|AMD64)$" AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  include(CheckCXXSourceCompiles)
  check_cxx_source_compiles("#include <features.h>
  #ifndef __GLIBC__
  #error glibc required
  #endif
  int main() { return 0; }" BLED_HAS_GLIBC)
  if(BLED_HAS_GLIBC AND EXISTS "/lib64/ld-linux-x86-64.so.2")
    set(direct_target linux64)
    set(values_name "libbledvalues1.so")
  endif()
endif()
option(BLED_LEGACY_VALUES "Build the earlier C++ value implementation for comparison" OFF)
if(direct_target AND BLED_LEGACY_VALUES)
  add_library(bledvalues SHARED host/host.cpp host/value_abi.cpp)
  target_compile_definitions(bledvalues PRIVATE BLED_VALUE_ABI)
  if(direct_target STREQUAL "win64")
    target_link_libraries(bledvalues PRIVATE shell32)
    set_target_properties(bledvalues PROPERTIES OUTPUT_NAME "BledValues-1")
  else()
    set_target_properties(bledvalues PROPERTIES OUTPUT_NAME bledvalues1 CXX_VISIBILITY_PRESET hidden)
    target_compile_options(bledvalues PRIVATE -fstack-protector-strong)
    set(map_file "${S}/host/values.map")
    target_link_options(bledvalues PRIVATE "LINKER:--version-script=${map_file}"
      "LINKER:-z,defs,-z,relro,-z,now,-z,noexecstack")
    set_property(TARGET bledvalues APPEND PROPERTY LINK_DEPENDS "${map_file}")
  endif()
elseif(direct_target)
  enable_language(C)
  add_subdirectory(values)
endif()
if(direct_target)
  set(direct_root "${D}/direct/$<CONFIG>")
  set(direct "${direct_root}/bledc-direct${CMAKE_EXECUTABLE_SUFFIX}")
  add_custom_command(OUTPUT "${direct}" "${direct_root}/${values_name}"
    COMMAND "${CMAKE_COMMAND}" "-DVM=$<TARGET_FILE:bledvm>" "-DIMAGE=${image}"
      "-DRUNTIME=$<TARGET_FILE_DIR:bledvalues>" "-DSOURCE=${S}/src" "-DOUTPUT=${direct}"
      "-DABI=${direct_target}" "-DVALUES=${values_name}" "-DAPP=bled-app${CMAKE_EXECUTABLE_SUFFIX}"
      -P "${S}/bootstrap/direct.cmake"
    DEPENDS bledvalues bledvm tool_image "${image}" ${modules} "${S}/bootstrap/direct.cmake" VERBATIM)
  add_custom_target(direct_compiler ALL DEPENDS "${direct}" "${direct_root}/${values_name}")
  install(TARGETS bledvalues RUNTIME DESTINATION bin LIBRARY DESTINATION bin)
  install(PROGRAMS "${direct}" DESTINATION bin)
  set(direct_suites direct)
endif()

include("${S}/bootstrap/link-target.cmake")
if(TARGET bledc-link)
  set(words_driver "$<TARGET_FILE:bledc>")
  set(words_dependency bledc)
  include("${S}/words/targets.cmake")
  install(DIRECTORY "${S}/words/" DESTINATION words FILES_MATCHING PATTERN "CMakeLists.txt" PATTERN "*.cmake")
  list(APPEND direct_suites linked word_linked archive)
  get_target_property(release_static bledvalues_static BLED_RELEASE_ARCHIVE)
  get_target_property(release_words bledvalues_words BLED_RELEASE_ARCHIVE)
  set(link_fields "-DRAW_WORDS=$<TARGET_FILE:bledvalues_words>" "-DPUBLIC_WORDS=${release_words}" "-DPUBLIC_STATIC=${release_static}"
    "-DWORDS_EXE=$<TARGET_FILE:bledc-words>" "-DWORD_INPUT=${word_file}"
    "-DLINKED=$<TARGET_FILE:bledc-link>" "-DSTATIC_ARCHIVE=$<TARGET_FILE:bledvalues_static>" "-DLINKED_INPUT=${link_file}")
endif()

include(CTest)
if(direct_target AND NOT BLED_LEGACY_VALUES)
  include("${S}/core/targets.cmake")
  include("${S}/system/targets.cmake")
endif()
if(BUILD_TESTING)
  add_test(NAME native-selftest COMMAND bledc selftest)
  add_test(NAME portable-selftest COMMAND bledvm "${image}" selftest)
  foreach(suite ${direct_suites} language diagnostics partition object_inputs word_inputs package rate run_inputs decompile chain_diff faults example_checks figure_checks review_checks project_checks lint_checks rule_checks bto_tests parts_checks language_checks matrix_checks observation_checks entry_checks tool_project text_locations public_examples expression_checks wrap_checks direction_checks alternate_checks alternate_queries alternate_changes fold_checks receipt_checks table_checks table_english excerpt_checks shipping_checks wasm_extract wasm_bindings native_checks wasm_exercises ticket_generation csv_checks development development_handlers development_catalog development_safety development_values development_replay development_wasm runner_checks process_checks workflow_checks sdk_checks measure_plan reproduce_checks forms_checks forms_runner roundtrip_checks view_edits view_faults view_runs view_suite view_errors mutants cli_faults duplicate_ops prefix_ops role_cases gate_cases case_suite field_ranges kit_contents closure_cases reproduce_all whole_cases origin_cases timing_cases port_checks platform_checks published_checks development_published development_records migration_checks owner_checks privacy_checks leaf_checks record_checks row_checks amount_checks scalar_checks markup_checks predicate_checks evidence_checks vendor_checks device_checks reference_checks drift_checks note_drift_checks figure_matrix_checks figure_plan_checks figure_refresh_checks detailed_checks state_word_checks edit_chain_checks view_tree_checks source_kit_checks recent_checks message_checks abi_checks measurement_checks validation_checks elf_checks sources_checks group_checks threshold_checks guide_checks exit_checks log_checks snapshot_checks aggregation_checks start_checks environment_checks store_tests suite_replay figure_faults figure_help figure_advice compiler_audit path_segments conform_advice collect_kits regression_checks unpack_kit coverage_checks native_layout link_runner receipt_tables rewrite_checks parity_checks maintainer contract_changes ingest_unit values standalone operation_edit test_project closure runtime_isa offline operations store http public_check supervisor wasm_output wasm_browser elf source_text program objects names wasm_data resources_plan dev_trial native tool_image conform devdb guard manifest units mock samples scan explain measure resources library functions bytes wasm graph ingest observations translations lowering ir view service starter notes tickets)
    add_test(NAME "${suite}" COMMAND "${CMAKE_COMMAND}"
      ${link_fields} "-DSUITE=${suite}" "-DBUILD=${D}" "-DBC=$<TARGET_FILE:bledc>"
      "-DDIRECT=${direct}" "-DDIRECT_ABI=${direct_target}" "-DHOST_ARCH=${CMAKE_HOST_SYSTEM_PROCESSOR}" "-DHOST_GENERATOR=${CMAKE_GENERATOR}"
      "-DVM=$<TARGET_FILE:bledvm>" "-DIMAGE=${image}" -P "${S}/tests/check.cmake")
    set_tests_properties("${suite}" PROPERTIES TIMEOUT 180)
  endforeach()
endif()

# Optional offline research tool. No scanner code is linked into the compiler.
set(index_src ${boot_data} "${S}/tools/blood-index.bled" "${S}/src/core.bled" "${front}" "${S}/src/spelling.bled"
              "${S}/src/bto.bled" "${S}/src/cpp.bled" "${S}/src/json.bled")
translate(scanner stage1 ${index_src} "${S}/tools/blood-signature.bled" "${S}/tools/blood-references.bled"
          "${S}/tools/blood-receivers.bled" "${S}/tools/blood-dispatch.bled")
add_executable(bled-index EXCLUDE_FROM_ALL "${D}/scanner.cpp")
target_link_libraries(bled-index PRIVATE host)
set(links_src ${index_src})
list(REMOVE_ITEM links_src "${S}/tools/blood-index.bled")
list(APPEND links_src "${S}/tools/blood-links.bled")
translate(links stage1 ${links_src})
add_executable(bled-links EXCLUDE_FROM_ALL "${D}/links.cpp")
target_link_libraries(bled-links PRIVATE host)
set(byte_src ${index_src} "${S}/src/fingerprint.bled" "${S}/tools/blood-byte.bled")
list(REMOVE_ITEM byte_src "${S}/tools/blood-index.bled")
translate(byte_study stage1 ${byte_src})
add_executable(bled-byte EXCLUDE_FROM_ALL "${D}/byte_study.cpp")
target_link_libraries(bled-byte PRIVATE host)
set(text_src ${byte_src} "${S}/tools/blood-text-rules.bled" "${S}/tools/blood-text.bled")
list(REMOVE_ITEM text_src "${S}/tools/blood-byte.bled")
translate(text_study stage1 ${text_src})
add_executable(bled-text EXCLUDE_FROM_ALL "${D}/text_study.cpp")
target_link_libraries(bled-text PRIVATE host)
set(slice_src ${byte_src}
    "${S}/tools/blood-slice-lex.bled" "${S}/tools/blood-slice-expr.bled"
    "${S}/tools/blood-slice-body.bled" "${S}/tools/blood-slice-lift.bled")
list(REMOVE_ITEM slice_src "${S}/tools/blood-byte.bled")
translate(slice_study stage1 ${slice_src})
add_executable(bled-slices EXCLUDE_FROM_ALL "${D}/slice_study.cpp")
target_link_libraries(bled-slices PRIVATE host)

install(FILES "${S}/README.md" "${S}/README.ja.md" "${S}/NOTICE" DESTINATION .)
install(FILES "${S}/../LICENSE" DESTINATION .)
install(DIRECTORY "${S}/docs/" DESTINATION docs FILES_MATCHING PATTERN "*.md")
install(FILES "${S}/library/browser.html" "${S}/library/units.blib" "${S}/library/bytes.blib" "${S}/library/patterns.json" "${S}/library/targets.json" "${S}/library/rules.json" "${S}/library/observations.json" "${S}/library/shared.blib" "${S}/library/fragments.blg" "${S}/library/surface.blg" DESTINATION library)
install(DIRECTORY "${data_dir}/host/" DESTINATION host)
install(DIRECTORY "${data_dir}/schemas/" DESTINATION schemas)
install(DIRECTORY "${S}/src/" DESTINATION src FILES_MATCHING PATTERN "*.bled")
install(DIRECTORY "${S}/values/" DESTINATION values FILES_MATCHING PATTERN "*.bled"
  PATTERN "*.h" PATTERN "*.c" PATTERN "*.map" PATTERN "CMakeLists.txt" PATTERN "*.cmake")
install(DIRECTORY "${S}/tests/" DESTINATION tests FILES_MATCHING PATTERN "*.json" PATTERN "*.bled" PATTERN "*.blib" PATTERN "*.txt" PATTERN "*.c")
# Produce example services from the checked JSON at build time. Neither
# compiler nor VM links any service outputs or fixtures.
set(service_examples "")
foreach(example notes tickets)
  file(GLOB public_inputs CONFIGURE_DEPENDS "${S}/../examples/${example}/*.json" "${S}/../examples/${example}/figures/*.json")
  set(svc "${D}/examples/${example}.bled")
  list(APPEND service_examples "${svc}")
  add_custom_command(OUTPUT "${svc}"
    COMMAND "${CMAKE_COMMAND}" "-DBC=$<TARGET_FILE:bledc>" "-DSOURCE=${S}/../examples/${example}" "-DOUTPUT=${svc}" -P "${S}/bootstrap/example.cmake"
    DEPENDS bledc ${public_inputs} "${S}/bootstrap/example.cmake" VERBATIM)
  install(FILES "${svc}" DESTINATION examples)
  install(DIRECTORY "${S}/../examples/${example}/" DESTINATION "examples/${example}"
    FILES_MATCHING PATTERN "*.json" PATTERN "lib.names.json" EXCLUDE PATTERN "db" EXCLUDE)
endforeach()
add_custom_target(bled_examples ALL DEPENDS ${service_examples})
