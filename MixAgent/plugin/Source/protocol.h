#pragma once

// MixAgent local protocol: JSONL over TCP 127.0.0.1:17000
// plugin -> daemon : hello / metrics / ack
// daemon -> plugin : command

namespace ma
{
    constexpr int kDaemonPort = 17000;
    constexpr const char* kDaemonHost = "127.0.0.1";

    // 31 x ISO 1/3-octave centres, 20 Hz .. 20 kHz
    inline constexpr float kCentres[] =
    {
        20.0f,   25.0f,   31.5f,   40.0f,   50.0f,   63.0f,   80.0f,
        100.0f,  125.0f,  160.0f,  200.0f,  250.0f,  315.0f,  400.0f,
        500.0f,  630.0f,  800.0f,  1000.0f, 1250.0f, 1600.0f, 2000.0f,
        2500.0f, 3150.0f, 4000.0f, 5000.0f, 6300.0f, 8000.0f, 10000.0f,
        12500.0f, 16000.0f, 20000.0f
    };

    inline constexpr int kBandCount = 31;

    // display curve resolution (log-spaced 20 Hz .. 20 kHz)
    inline constexpr int kCurvePoints = 160;

    inline const char* bandLabel(int i)
    {
        static const char* names[kBandCount] =
        {
            "20","25","31","40","50","63","80",
            "100","125","160","200","250","315","400",
            "500","630","800","1k","1.3k","1.6k","2k",
            "2.5k","3.2k","4k","5k","6.3k","8k","10k",
            "13k","16k","20k"
        };
        if (i < 0 || i >= kBandCount) return "";
        return names[i];
    }

    inline const char* bandName(int i)
    {
        static const char* keys[kBandCount] =
        {
            "b20","b25","b31","b40","b50","b63","b80",
            "b100","b125","b160","b200","b250","b315","b400",
            "b500","b630","b800","b1k","b1250","b1600","b2k",
            "b2500","b3150","b4k","b5k","b6300","b8k","b10k",
            "b12500","b16k","b20k"
        };
        if (i < 0 || i >= kBandCount) return "";
        return keys[i];
    }
}