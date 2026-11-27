# JS array property-write providers — static ARM32 slice

原件固定为 `libyoyo` ARM32 ELF SHA-256 `3bbedd09ad0cc60f3f3cad86a257275f841d3910c11f05985bcaecc6bc0fbe3a`。本切片只覆盖 `JSArrayPut` 的两个直接 provider：`SetArrayEntry@0x247904` 与 `_ZN12YYObjectBase3AddEPKcPvi@0x199b20`。代码在 `reconstruction/reverse-v1/cpp/object_base/js_put_helpers.cpp`；当前源 SHA-256 `cee4ed83c107bec274e163ecacd43f2d8b4cccdbb60264855501c190f8940e0f`。

证据档位：两个函数为 `bytecode_anchored` 静态候选。没有执行原件或候选；没有声明原版运行等价、完整 YYObjectBase/RValue 布局或所有权语义。

## 原件锚点与译文合同

- `_Z13SetArrayEntryP12YYObjectBasejP6RValue`：`0x247904`, 868B，216 条 ARM 指令字 + 池字 `0x247c64`。扩容用 `((capacity + 2*capacity) >> 1)`，不足以容纳 index 时升至 `index+1`；`MemoryManager::ReAlloc` 实参含精确路径 `jni/../jni/yoyo/../../../Platform/MemoryManager.h`、line 74、`false`。只初始化新增槽的 `+0x0c`，gap 扫描、kind 分派、清理、数组计数/back-pointer 写入和最终 `+0x08` 写入按原件路径保留。各字段仍是 raw offset，不推导完整类布局。
- `_ZN12YYObjectBase3AddEPKcPvi`：`0x199b20`, 100B / 25 个 ARM 指令字。先过 `IsExtensible`，再调用 `FindOrAllocValue`；原清理谓词为 `((rawKind-1)&0x00fffffc)==0`，随后按顺序写不透明 value word、attributes、kind `3`。不复制 RValue，不补完整类布局。源码候选使用 `void` 只是不赋予调用者不消费的 `r0` 以语义。
- `JSArrayPut@0x247c68` 的两个原件 call site：`0x247d00 -> SetArrayEntry@0x247904`；`0x247d24 -> Add(const char*, void*, int)@0x199b20`。父级 O0/O2 对象分别在 `0x638/0x2e8` 与 `0x6a4/0x29c` 保留对应 `R_ARM_CALL`，目标符号为同 TU 的 GLOBAL 定义。此为 ET_REL 对象级绑定证据，不是组合/最终链接证明。

## 父级直接 BL/BLX 调用点普查

对固定原件全可执行镜像做一次流式 `llvm-objdump -d --no-show-raw-insn` immediate BL/BLX 目标匹配，得到：`SetArrayEntry` 4 站 / 3 个具名 callers（`JSArrayPut@0x247c68:0x247d00`、`JS_Array_prototype_push@0x24f7f8:0x24f944`、`JS_Array_prototype_concat@0x259af8:0x259be8/0x259c4c`）；`Add(Pvi)` 5 站 / 4 个具名 callers（`JS_SetupBuiltinAccessorFunction@0x23ff10:0x23ff5c`、`JS_StringSetup@0x24269c:0x242ab4`、`JSArrayPut@0x247c68:0x247d24`、`JS_String@0x2583e4:0x2585a4/0x258748`）；`JSArrayPut` 7 站 / 5 个具名 callers；`FindOrAllocValue@0x196bc4` 10 站 / 10 个具名 callers，其中含 `DoPop@0xe65e4` 与多个 `YYObjectBase::Add` overload。此 census 只证明直接 immediate BL/BLX：间接、表指针、数据引用与匿名区域调用仍开放，不能称全引用闭合。

## 父级复核与纠正

父级按原始 ELF 的字节窗口重算两个 body SHA 和 242 条逐字词账：SetArrayEntry 217/217、Add(Pvi) 25/25，地址序列完整、原字不匹配为 0。池字 `0x247c64` 经 `ADD` 位点 `0x247a80` 的 PC base `0x247a88` 解到 `0x331038`，原始 PT_LOAD 文件字节为该 MemoryManager.h 路径。

原字 `0x247b68` 把 incoming string pointer 读入 `r3`，更新 refcount 后通过 `0x247a38` store 仍使用已读值。worker 候选重新读取 `assignedValue+0`；父级已改为使用保存的 `incomingString`，保持原始数据流。

父级对当前源 SHA-256 `cee4ed83c107bec274e163ecacd43f2d8b4cccdbb60264855501c190f8940e0f` 以只读 frozen snapshot 按 ARMv7 O0/O2、`-Wall -Wextra -Werror -MMD` 重编；10 个源/头输入逐项绑定，依赖集合两档相同，O0/O2 `.text` 与 r2 旧候选逐字节相等。object_base module gate r11 实际退出码 0，报告 `ok=true`、0 errors、87 functions、89 symbols、5334 word rows；`test_verify_cpp_module.py` 实际退出码 0，28/28 `OK`。原字审计在单次读入字节上先强制检查 ELF SHA 与 ledger SHA，正确 pin 阳性退出码 0、错误 image pin 和错误 ledger pin 两个负控均以指定 mismatch 退出码 2。以上只证明静态原字/源登记/目标构建；模块门不证明语义、组合链接或执行，O0/O2 对象不声称运行等价。

当前最终父级收口回执：`/data/data/com.termux/files/home/.hermes/reports/cally-array-write-parent-accept-r3-correction-20261127/parent-acceptance-r4-closeout.json`。底层 r3 静态门回执 `parent-acceptance-r3.json` 保留为独立构建/审计快照，三路复审与非阻塞证据 caveat 见同目录 `review/production-r3.json`、`review/evidence-r3.json`、`review/integration-r3.json`、`review/evidence-adjudication-r3.json`。r2 回执仅绑定旧源 SHA `5d1e8ef3b0171a04ce6394dc68eee8dfa28de9a28c47cf52713b768a50ee0ad7`；不认证当前源或 r4 closeout。

## 未闭合项

- Add(Pvi) 仍直接依赖未恢复的 `_ZN12YYObjectBase16FindOrAllocValueEPKc@0x196bc4`；这是下一条函数恢复线。
- 未做组合/最终链接、EHABI、完整 caller census 或完整对象布局恢复；未测试故障/并发路径。
- 原件和候选均未执行；行为差分/运行等价未测。