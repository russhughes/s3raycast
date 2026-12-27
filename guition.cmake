# Custom Guition firmware. Keep the board manifest and both native modules.
include("${CMAKE_CURRENT_LIST_DIR}/../s3lcd/src/micropython.cmake")
list(REMOVE_ITEM MICROPY_FROZEN_MANIFEST "${S3LCD_MANIFEST}")
include("${CMAKE_CURRENT_LIST_DIR}/src/micropython.cmake")
