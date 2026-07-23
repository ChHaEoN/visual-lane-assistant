cmake_minimum_required(VERSION 3.20)
project(sensor_recorder CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(OpenCV REQUIRED)

add_executable(sensor_recorder main.cpp)
target_link_libraries(sensor_recorder PRIVATE ${OpenCV_LIBS})
target_include_directories(sensor_recorder PRIVATE ${OpenCV_INCLUDE_DIRS})

if(WIN32)
    # Prebuilt OpenCV Windows package ships as a single opencv_world DLL plus
    # a separate MSMF videoio backend DLL; copy both next to the exe so it
    # runs without requiring the OpenCV bin dir on PATH.
    add_custom_command(TARGET sensor_recorder POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            "$<IF:$<CONFIG:Debug>,${OpenCV_DIR}/x64/vc16/bin/opencv_world4100d.dll,${OpenCV_DIR}/x64/vc16/bin/opencv_world4100.dll>"
            "$<IF:$<CONFIG:Debug>,${OpenCV_DIR}/x64/vc16/bin/opencv_videoio_msmf4100_64d.dll,${OpenCV_DIR}/x64/vc16/bin/opencv_videoio_msmf4100_64.dll>"
            $<TARGET_FILE_DIR:sensor_recorder>
    )
endif()
