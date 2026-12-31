# The Bled compiler can generate a complete PE/ELF program against this
# adapter. It has no dependency on compiled Bled code or an existing CLI.
function(bled_platform_library)
  set(host_src "${CMAKE_CURRENT_FUNCTION_LIST_DIR}")
  add_library(bledplatform SHARED "${host_src}/platform_api.c" "${host_src}/platform.h"
    "${host_src}/system.h" "${host_src}/words.h")
  set_target_properties(bledplatform PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED ON
    C_EXTENSIONS OFF C_VISIBILITY_PRESET hidden
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}" RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}"
    ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
  if(WIN32 AND MSVC)
    set_target_properties(bledplatform PROPERTIES OUTPUT_NAME BledPlatform-1
      MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
    target_link_libraries(bledplatform PRIVATE shell32)
    target_compile_options(bledplatform PRIVATE /utf-8 /bigobj /Brepro /W3 /wd4996)
    target_link_options(bledplatform PRIVATE /STACK:16777216 /INCREMENTAL:NO /DYNAMICBASE /NXCOMPAT /Brepro)
  elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    set_target_properties(bledplatform PROPERTIES OUTPUT_NAME bledplatform1)
    target_compile_options(bledplatform PRIVATE -fstack-protector-strong)
    target_link_options(bledplatform PRIVATE "LINKER:--version-script=${host_src}/platform.map"
      "LINKER:-z,defs,-z,relro,-z,now,-z,noexecstack")
    set_property(TARGET bledplatform APPEND PROPERTY LINK_DEPENDS "${host_src}/platform.map")
  else()
    message(FATAL_ERROR "Use MSVC x64 on Windows, GCC or Clang on Linux x86-64")
  endif()
  install(TARGETS bledplatform LIBRARY DESTINATION bin RUNTIME DESTINATION bin)
endfunction()
