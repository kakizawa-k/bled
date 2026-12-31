# The native compiler reissues the release archive with public member
# names and checks that the symbols remain associated with the same input.
function(bled_release_archive target compiler provider)
  if(WIN32)
    set(abi win64)
  else()
    set(abi linux64)
  endif()
  get_target_property(name ${target} OUTPUT_NAME)
  set(file "${CMAKE_STATIC_LIBRARY_PREFIX}${name}${CMAKE_STATIC_LIBRARY_SUFFIX}")
  set(out "${CMAKE_CURRENT_BINARY_DIR}/distribution/$<CONFIG>/${file}")
  set(release "$<NOT:$<OR:$<CONFIG:Debug>,$<CONFIG:RelWithDebInfo>>>")
  set(script "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/export.cmake")
  add_custom_target(${target}_export ALL
    COMMAND "${CMAKE_COMMAND}" "-DRELEASE=${release}" "-DCOMPILER=${compiler}"
      "-DABI=${abi}" "-DINPUT=$<TARGET_FILE:${target}>" "-DOUTPUT=${out}"
      -P "${script}"
    DEPENDS ${target} ${provider} "${script}" VERBATIM)
  install(FILES "$<${release}:${out}>" DESTINATION lib)
  set_property(TARGET ${target} PROPERTY BLED_RELEASE_ARCHIVE "$<${release}:${out}>")
endfunction()
