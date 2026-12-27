add_library(usermod_s3raycast INTERFACE)
target_sources(usermod_s3raycast INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/s3raycast.c
    ${CMAKE_CURRENT_LIST_DIR}/raycast.c
    ${CMAKE_CURRENT_LIST_DIR}/fixed.c)
# Include s3lcd first in the combined user module manifest to enable direct output.
if(TARGET usermod_s3lcd)
    get_filename_component(lcd_src "${S3LCD_MANIFEST}" DIRECTORY)
    target_include_directories(usermod_s3raycast INTERFACE "${lcd_src}/src")
    target_compile_definitions(usermod_s3raycast INTERFACE S3RAYCAST_LCD=1)
endif()
target_link_libraries(usermod INTERFACE usermod_s3raycast)
