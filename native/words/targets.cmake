# Native .bled word functions + a small platform and memory adapter.
# Reuse the same application object as bledc-link in the complete build.
if(TARGET bledc-link)
  set(word_file "${D}/words/$<CONFIG>/bled-words.${link_suffix}")
else()
  # A standalone build uses the same input compiler for all configurations.
  set(word_file "${D}/words/bled-words.${link_suffix}")
endif()
file(GLOB word_modules CONFIGURE_DEPENDS "${S}/values/src/*.bled")
add_custom_command(OUTPUT "${word_file}"
  COMMAND "${CMAKE_COMMAND}" "-DCOMPILER=${words_driver}" "-DKIND=words" "-DINITIAL=${words_initial}" "-DDATA=${data_dir}"
    "-DABI=${direct_target}" "-DSOURCE=${S}/values/src" "-DOUTPUT=${word_file}"
    -P "${S}/words/emit.cmake"
  DEPENDS ${words_dependency} ${word_modules} "${S}/words/emit.cmake" VERBATIM)
if(words_reuse)
  set(recreated "${D}/lib/${words_name}")
  add_custom_command(OUTPUT "${recreated}"
    COMMAND "${CMAKE_COMMAND}" "-DRELEASE=ON" "-DCOMPILER=${words_driver}" "-DABI=${direct_target}"
      "-DINPUT=${words_archive}" "-DOUTPUT=${recreated}" "-DVALUES=${S}/values/src"
      -P "${S}/values/export.cmake"
    DEPENDS ${words_dependency} ${word_modules} "${words_archive}" "${S}/values/export.cmake" VERBATIM)
  add_custom_target(bled_rebuild_library DEPENDS "${recreated}" "${word_file}")
  add_library(bledvalues_words STATIC IMPORTED)
  set_target_properties(bledvalues_words PROPERTIES IMPORTED_LOCATION "${recreated}")
  add_executable(bledc-words "${link_file}")
  add_dependencies(bledc-words bled_rebuild_library)
  set_target_properties(bledc-words PROPERTIES LINKER_LANGUAGE C)
  target_link_libraries(bledc-words PRIVATE bledvalues_words)
  if(MSVC)
    target_link_libraries(bledc-words PRIVATE shell32)
    target_link_options(bledc-words PRIVATE /STACK:16777216 /INCREMENTAL:NO /Brepro /DYNAMICBASE /NXCOMPAT)
  else()
    target_link_libraries(bledc-words PRIVATE m)
    target_link_options(bledc-words PRIVATE -pie "LINKER:-z,defs,-z,relro,-z,now,-z,noexecstack")
  endif()
  install(TARGETS bledc-words RUNTIME DESTINATION bin)
  install(FILES "${recreated}" DESTINATION lib)
  return()
endif()
set_source_files_properties("${word_file}" PROPERTIES EXTERNAL_OBJECT TRUE GENERATED TRUE)
add_library(bledvalues_words STATIC "${S}/values/entry.c" "${word_file}"
  "${S}/values/platform.h" "${S}/values/words.h" "${S}/values/system.h" "${S}/values/single.h")
target_compile_definitions(bledvalues_words PRIVATE BLED_NATIVE_WORDS BLED_STATIC)
set_target_properties(bledvalues_words PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED ON C_EXTENSIONS OFF
  POSITION_INDEPENDENT_CODE ON ARCHIVE_OUTPUT_DIRECTORY "${D}/lib")
add_executable(bledc-words "${link_file}")
set_target_properties(bledc-words PROPERTIES LINKER_LANGUAGE C)
target_link_libraries(bledc-words PRIVATE bledvalues_words)
if(TARGET bledc-link)
  add_dependencies(bledc-words bled_link_object)
endif()
if(MSVC)
  set_target_properties(bledvalues_words PROPERTIES OUTPUT_NAME BledValues-1-words
    MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
  target_compile_options(bledvalues_words PRIVATE /utf-8 /bigobj /Brepro /W3 /wd4996)
  target_link_libraries(bledvalues_words PUBLIC shell32)
  target_link_options(bledc-words PRIVATE /STACK:16777216 /INCREMENTAL:NO /Brepro /DYNAMICBASE /NXCOMPAT)
else()
  set_target_properties(bledvalues_words PROPERTIES OUTPUT_NAME bledvalues1_words)
  target_compile_options(bledvalues_words PRIVATE -fstack-protector-strong)
  target_link_libraries(bledvalues_words PUBLIC m)
  target_link_options(bledc-words PRIVATE -pie "LINKER:-z,defs,-z,relro,-z,now,-z,noexecstack")
endif()
install(TARGETS bledc-words RUNTIME DESTINATION bin)
include("${S}/values/archive.cmake")
if(TARGET bledc)
  bled_release_archive(bledvalues_words "$<TARGET_FILE:bledc>" bledc)
else()
  bled_release_archive(bledvalues_words "$<TARGET_FILE:bledc-words>" bledc-words)
endif()
