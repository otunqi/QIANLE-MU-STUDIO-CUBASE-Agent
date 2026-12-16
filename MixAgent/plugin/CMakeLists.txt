cmake_minimum_required(VERSION 3.22)
project(MixAgent VERSION 1.0.0)

if (NOT DEFINED JUCE_DIR)
    if (APPLE)
        set(JUCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/JUCE")
    else()
        set(JUCE_DIR "C:/Users/Administrator/Tools/sdks/JUCE")
    endif()
endif()

add_subdirectory(${JUCE_DIR} JUCE)

juce_add_plugin(MixAgent
    COMPANY_NAME "MuStudio"
    BUNDLE_ID "com.mustudio.mixagent"
    IS_SYNTH FALSE
    NEEDS_MIDI_INPUT FALSE
    NEEDS_MIDI_OUTPUT FALSE
    IS_MIDI_EFFECT FALSE
    COPY_PLUGIN_AFTER_BUILD FALSE
    PLUGIN_MANUFACTURER_CODE MuSt
    PLUGIN_CODE MxAg
    FORMATS VST3 Standalone
    PRODUCT_NAME "MixAgent")

target_sources(MixAgent PRIVATE
    Source/PluginProcessor.cpp
    Source/PluginEditor.cpp
    Source/Analyzer.cpp
    Source/Comms.cpp)

target_include_directories(MixAgent PRIVATE Source)

if(MSVC)
    target_compile_options(MixAgent PRIVATE /utf-8 /MP)
endif()

target_compile_definitions(MixAgent PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0
    JUCE_DISPLAY_SPLASH_SCREEN=0
    JUCE_REPORT_APP_USAGE=0)

target_link_libraries(MixAgent PRIVATE
    juce::juce_audio_utils
    juce::juce_gui_basics
    juce::juce_dsp
    PUBLIC
    juce::juce_recommended_config_flags
    juce::juce_recommended_warning_flags)
