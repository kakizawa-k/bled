
# Link a native executable directly from a Bled-generated COFF / ELF
# object and the static implementation of the BledValues-1 interface.
if(direct_target AND TARGET bledvalues_static)
  if(direct_target STREQUAL "win64")
    set(link_suffix obj)
  else()
    set(link_suffix o)
  endif()
  set(link_file "${D}/linked/$<CONFIG>/bled-app.${link_suffix}")
  add_custom_command(OUTPUT "${link_file}"
    COMMAND "${CMAKE_COMMAND}" "-DCOMPILER=$<TARGET_FILE:bledc>"
      "-DABI=${direct_target}" "-DSOURCE=${S}/src" "-DOUTPUT=${link_file}"
      -P "${S}/bootstrap/link.cmake"
    DEPENDS bledc ${modules} "${S}/bootstrap/link.cmake" VERBATIM)
  set_source_files_properties("${link_file}" PROPERTIES EXTERNAL_OBJECT TRUE GENERATED TRUE)
  add_custom_target(bled_link_object DEPENDS "${link_file}")
  add_executable(bledc-link "${link_file}")
  add_dependencies(bledc-link bled_link_object)
  set_target_properties(bledc-link PROPERTIES LINKER_LANGUAGE C)
  target_link_libraries(bledc-link PRIVATE bledvalues_static)
  if(MSVC)
    target_link_options(bledc-link PRIVATE /STACK:16777216 /INCREMENTAL:NO /Brepro /DYNAMICBASE /NXCOMPAT)
  else()
    target_link_options(bledc-link PRIVATE -pie "LINKER:-z,defs,-z,relro,-z,now,-z,noexecstack")
  endif()
  install(TARGETS bledc-link RUNTIME DESTINATION bin)
endif()
