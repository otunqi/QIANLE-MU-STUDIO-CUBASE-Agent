cmake_minimum_required(VERSION 3.22)
project(MyPlugin VERSION 1.0.0)

# JUCE 位置：优先用 -DJUCE_DIR 传入，否则用本机默认安装
if (NOT DEFINED JUCE_DIR)
    set(JUCE_DIR "C:/Users/Administrator/Tools/sdks/JUCE")
endif()

add_subdirectory(${JUCE_DIR} JUCE)

juce_add_plugin(MyPlugin
    COMPANY_NAME "YourCompany"
    IS_SYNTH FALSE
    NEEDS_MIDI_INPUT FALSE
    NEEDS_MIDI_OUTPUT FALSE
    IS_MIDI_EFFECT FALSE
    COPY_PLUGIN_AFTER_BUILD FALSE
    PLUGIN_MANUFACTURER_CODE Your
    PLUGIN_CODE Mypl
    FORMATS VST3 Standalone
    PRODUCT_NAME "MyPlugin")

target_sources(MyPlugin PRIVATE Plugin.cpp)

if (MSVC)
    target_compile_options(MyPlugin PRIVATE /utf-8)
endif()

target_compile_definitions(MyPlugin PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0)

target_link_libraries(MyPlugin PRIVATE
    juce::juce_audio_utils
    juce::juce_dsp
    PUBLIC
    juce::juce_recommended_config_flags
    juce::juce_recommended_warning_flags)
