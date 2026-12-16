#pragma once

// MixAgent 本地通信协议：JSONL（每行一个 JSON 对象），TCP 127.0.0.1:17000
// 插件实例 -> 守护进程：hello / metrics / ack / bye
// 守护进程 -> 插件：command

namespace ma
{
    constexpr int           kDaemonPort   = 17000;
    constexpr const char*  kDaemonHost   = "127.0.0.1";

    struct Band
    {
        const char* name;
        float lo;
        float hi;
    };

    inline constexpr Band kBands[] =
    {
        { "sub",     20.0f,   60.0f   },
        { "low",     60.0f,   200.0f  },
        { "lowmid",  200.0f,  500.0f  },
        { "mid",     500.0f,  2000.0f },
        { "highmid", 2000.0f, 6000.0f },
        { "high",    6000.0f, 16000.0f },
    };

    inline constexpr int kBandCount = 6;

    inline const char* bandName(int i)
    {
        return kBands[i].name;
    }
}
