# reverse-v1/java — 原版 Android `classes.dex` 逆向清单

本目录记录原版 APK 内 `classes.dex` 的静态盘点与逆向进度基线。仅作只读元数据统计，不改动任何 `c/`、`cpp/`、`functions.json` 或 `native_evidence.db`。

## 文件与身份（DEX Identity）

| 字段 | 值 |
| --- | --- |
| 来源（外部只读拷贝） | `shell32/apk/classes.dex` |
| DEX Magic | `dex\n035\x00` |
| 大小 | `1,959,888` bytes |
| SHA-256 | `52513c64db17d96ed35af96f3b473a6dbdd10d0aa063386503c35ca826f58c4d` |
| 清单文件 | `classes_inventory.json` (`schema`: `"cally-dex-inventory/1"`) |

### DEX 总表（Totals）

| 索引表 | 数量 |
| --- | ---: |
| `strings` | 18,203 |
| `types` | 2,343 |
| `protos` | 3,330 |
| `fields` | 6,829 |
| `methods` | 15,069 |
| `class_defs` | 1,552 |

## 包分布汇总（Game/Runner vs Third-Party）

全部 **1,552** 个 `class_defs` 中：

- **Game / Runner**：**119** 类（7.67%）= `com.vdogames.callyscaves2` (**77**) + `com.yoyogames.runner` (**42**)
- **第三方库（Third-Party）**：**1,433** 类（92.33%）

| 包前缀 | 类别 | 类数 |
| --- | --- | ---: |
| `com.vdogames.callyscaves2` | game/runner | 77 |
| `com.yoyogames.runner` | game/runner | 42 |
| `android.support` | third-party | 1,123 |
| `com.jirbo.adcolony` | third-party | 166 |
| `org.ini4j` | third-party | 41 |
| `org.ini4j.spi` | third-party | 29 |
| `android.arch` | third-party | 28 |
| `com.immersion.hapticmediasdk` | third-party | 23 |
| `rrrrrr` | third-party | 13 |
| `com.android.vending` | third-party | 6 |
| `com.immersion.content` | third-party | 4 |
| **合计** | | **1,552** |

## 当前逆向状态（RE Status）

- **完整逆向**：**0 / 119**（0%）
- **探针桩（`stub_only_probe`）**：**2 / 119**（仅用于 live-mem 探测）
  - `Lcom/vdogames/callyscaves2/RunnerActivity;` → `reconstruction/live-mem/shell32/stubsrc/com/vdogames/callyscaves2/RunnerActivity.java`
  - `Lcom/yoyogames/runner/RunnerJNILib;` → `reconstruction/live-mem/shell32/stubsrc/com/yoyogames/runner/RunnerJNILib.java`
- **未开始（`not_started`）**：**117 / 119**

## Game/Runner 方法数 Top 15

按 `direct_methods_count + virtual_methods_count` 降序排列（`D`=direct，`V`=virtual，`S`=static field，`I`=instance field）：

| 类描述符 | 总方法 (D / V) | 总字段 (S / I) | 逆向状态 |
| --- | ---: | ---: | --- |
| `Lcom/yoyogames/runner/RunnerJNILib;` | 147 (147 / 0) | 21 (21 / 0) | `stub_only_probe` |
| `Lcom/vdogames/callyscaves2/RunnerActivity;` | 54 (12 / 42) | 50 (39 / 11) | `stub_only_probe` |
| `Lcom/vdogames/callyscaves2/AdvertisingBase;` | 33 (2 / 31) | 6 (0 / 6) | `not_started` |
| `Lcom/vdogames/callyscaves2/RunnerSocial;` | 31 (1 / 30) | 0 (0 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/IAdvertising;` | 28 (0 / 28) | 0 (0 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/RunnerAdExt;` | 28 (1 / 27) | 0 (0 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/Gamepad;` | 22 (22 / 0) | 15 (15 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/ExtensionBase;` | 21 (1 / 20) | 0 (0 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/IExtensionBase;` | 20 (0 / 20) | 0 (0 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/IRunnerBilling;` | 15 (3 / 12) | 4 (4 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/GenericDevice;` | 14 (4 / 10) | 47 (44 / 3) | `not_started` |
| `Lcom/vdogames/callyscaves2/RunnerFacebook;` | 14 (1 / 13) | 0 (0 / 0) | `not_started` |
| `Lcom/vdogames/callyscaves2/nVidiaShieldDevice;` | 14 (4 / 10) | 47 (44 / 3) | `not_started` |
| `Lcom/vdogames/callyscaves2/GameStickDevice;` | 13 (5 / 8) | 10 (7 / 3) | `not_started` |
| `Lcom/vdogames/callyscaves2/MogaDevice;` | 13 (5 / 8) | 12 (9 / 3) | `not_started` |

> `RunnerJNILib`（147 个 direct 方法，覆盖全部 JNI 桥接入口）与 `RunnerActivity`（54 个方法、50 个字段）是 Java 层与 `libyoyo.so` 交互的核心枢纽。其余类多为广告、社交、计费、扩展接口及手柄设备适配。
