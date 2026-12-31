# The complete build compares the VM route with the standalone C17 route.
if(TARGET bled-initial-native)
  set(system_initial ON)
  set(system_driver bled-initial-native)
else()
  set(system_initial OFF)
  set(system_driver bledvm)
endif()
set(system_home "${D}/native-kit/$<CONFIG>")
set(system_program "${system_home}/bin/bledc${CMAKE_EXECUTABLE_SUFFIX}")
file(GLOB system_values CONFIGURE_DEPENDS "${S}/values/src/*.bled")
set(system_requirements ${system_driver} ${resource_deps} ${modules} ${system_values})
if(NOT system_initial)
  list(APPEND system_requirements tool_image "${image}")
endif()
add_custom_command(OUTPUT "${system_program}"
  COMMAND "${CMAKE_COMMAND}" "-DBOOT=$<TARGET_FILE:${system_driver}>" "-DINITIAL=${system_initial}" "-DIMAGE=${image}"
    "-DSOURCE=${S}" "-DDATA=${data_dir}" "-DOUTPUT=${system_program}" "-DABI=${direct_target}"
    "-DAPP=bled-app${CMAKE_EXECUTABLE_SUFFIX}" -P "${S}/system/build.cmake"
  DEPENDS ${system_requirements} "${S}/system/build.cmake" VERBATIM)
add_custom_target(system_compiler ALL DEPENDS "${system_program}")
if(system_initial)
  install(PROGRAMS "${system_program}" DESTINATION bin)
else()
  install(PROGRAMS "${system_program}" DESTINATION bin RENAME "bledc-native${CMAKE_EXECUTABLE_SUFFIX}")
endif()
if(BUILD_TESTING)
  if(system_initial)
    add_test(NAME system-seed COMMAND "${system_program}" standalone seed "${S}" --compare "${seed}")
    set_tests_properties(system-seed PROPERTIES TIMEOUT 253)
  endif()
  foreach(job IN ITEMS selftest rebuild sample files)
    add_test(NAME "system-${job}" COMMAND "${CMAKE_COMMAND}"
      "-DBUILD=${D}" "-DABI=${direct_target}" "-DSOURCE=${S}" "-DWHAT=${job}"
      "-DAPP=bled-app${CMAKE_EXECUTABLE_SUFFIX}" "-DDRIVER=${system_program}" -P "${S}/system/check.cmake")
    set_tests_properties("system-${job}" PROPERTIES TIMEOUT 258)
  endforeach()
endif()
