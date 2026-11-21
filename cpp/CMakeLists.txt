cmake_minimum_required(VERSION 3.16)
project(robot_navigation LANGUAGES CXX)

if(MSVC)
    add_compile_options(/W4)
elseif(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    add_compile_options(-Wall -Wextra -Wpedantic)
endif()

add_library(robot_core src/core.cpp src/vision.cpp)
target_include_directories(robot_core PUBLIC include)
target_compile_features(robot_core PUBLIC cxx_std_17)
set_target_properties(robot_core PROPERTIES CXX_EXTENSIONS OFF)

add_executable(robot_cpp_sim src/main.cpp)
target_link_libraries(robot_cpp_sim PRIVATE robot_core)

add_executable(robot_cpp_vision src/vision_main.cpp)
target_link_libraries(robot_cpp_vision PRIVATE robot_core)

include(CTest)
if(BUILD_TESTING)
    add_executable(robot_core_tests tests/core_tests.cpp)
    target_link_libraries(robot_core_tests PRIVATE robot_core)
    add_test(NAME robot_core COMMAND robot_core_tests)
    add_executable(robot_vision_tests tests/vision_tests.cpp)
    target_link_libraries(robot_vision_tests PRIVATE robot_core)
    add_test(NAME robot_vision COMMAND robot_vision_tests)
endif()
