# The full build emits Bled directly with bledvm. The standalone build
# uses the portable C17 bootstrap. Both use a system library built once.
include("${S}/values/platform_api.cmake")
bled_platform_library()
if(TARGET bled-initial-core)
  set(core_initial ON)
  set(core_driver bled-initial-core)
else()
  set(core_initial OFF)
  set(core_driver bledvm)
endif()
if(direct_target STREQUAL "win64")
  set(platform_name BledPlatform-1.dll)
else()
  set(platform_name libbledplatform1.so)
endif()
set(core_home "${D}/core-kit/$<CONFIG>")
set(core_bin "${core_home}/bin")
set(core_program "${core_bin}/bledc-core${CMAKE_EXECUTABLE_SUFFIX}")
file(GLOB core_values CONFIGURE_DEPENDS "${S}/values/src/*.bled")
set(core_modules "")
foreach(input IN LISTS core_values)
  get_filename_component(filename "${input}" NAME)
  list(APPEND core_modules "${core_home}/values/src/${filename}")
endforeach()
set(core_requirements ${core_driver} bledplatform ${resource_deps} ${modules} ${core_values})
if(NOT core_initial)
  list(APPEND core_requirements tool_image "${image}")
endif()
add_custom_command(OUTPUT "${core_program}" "${core_bin}/${platform_name}" ${core_modules}
  COMMAND "${CMAKE_COMMAND}" "-DBOOT=$<TARGET_FILE:${core_driver}>" "-DINITIAL=${core_initial}" "-DIMAGE=${image}"
    "-DSYSTEM=$<TARGET_FILE:bledplatform>" "-DSOURCE=${S}" "-DDATA=${data_dir}"
    "-DOUTPUT=${core_program}" "-DABI=${direct_target}" "-DKIT=${core_home}"
    "-DAPP=bled-app${CMAKE_EXECUTABLE_SUFFIX}" -P "${S}/core/build.cmake"
  DEPENDS ${core_requirements} "${S}/core/build.cmake" VERBATIM)
add_custom_target(core_compiler ALL DEPENDS "${core_program}" "${core_bin}/${platform_name}" ${core_modules})
install(PROGRAMS "${core_program}" DESTINATION bin)
if(BUILD_TESTING)
  if(core_initial)
    add_test(NAME core-seed COMMAND "${core_program}" standalone seed "${S}" --compare "${seed}")
    set_tests_properties(core-seed PROPERTIES TIMEOUT 156)
  endif()
  foreach(job IN ITEMS selftest rebuild sample)
    add_test(NAME "core-${job}" COMMAND "${CMAKE_COMMAND}"
      "-DBUILD=${D}" "-DABI=${direct_target}" "-DKIT=${core_home}" "-DSOURCE=${S}"
      "-DWHAT=${job}" "-DSYSTEM=${platform_name}" "-DAPP=bled-app${CMAKE_EXECUTABLE_SUFFIX}"
      "-DDRIVER=${core_program}" -P "${S}/core/check.cmake")
    set_tests_properties("core-${job}" PROPERTIES TIMEOUT 242)
  endforeach()
endif()
