# 看懂模型與顯卡：從模型名稱到「這張卡跑得動嗎」

目標：打開 Hugging Face 或 Ollama 的模型頁，能在一分鐘內說出「這是什麼模型、適不適合我、我的卡跑不跑得動」。

這份文件寫給第一次自己挑模型的人。你可能遇過這些狀況：`Qwen3-8B`、`Qwen3-8B-Base`、`Qwen3-8B-FP8`、`qwen3:8b-q4_K_M` 看起來都一樣；model card 上寫 `30B-A3B`、`Instruct`、`GGUF` 不知道在說什麼；顯卡規格表上的 Tensor Core、CUDA Core、TFLOPS 不知道該看哪一個。讀完這份，再打開 [顯存計算機](vram-calculator.html) 自己算一次。

> **第一次讀？** 先看 [新手版圖解 guide.html](guide.html)：同樣的內容拆成十步，每步一句話結論，附「小數怎麼存」、量化與顯存的互動小圖。這份是完整版，留著查公式和細節。

> **對應教材**：第 1 章 [1.9 聊天模型是怎麼練出來的](../01-transformer-and-prompt/01-how-llms-work.md#19-聊天模型是遷移學習的產物先學接龍再學聽話)、[1.10 開放權重與本地模型](../01-transformer-and-prompt/01-how-llms-work.md#110-開放權重與商業-api-的差別只在參數檔放在誰那裡)；第 3 章 [3.4 LoRA 省的是梯度與優化器狀態](../01-transformer-and-prompt/03-finetuning-and-lora.md#34-可訓練參數通常不到-1真正省下的是梯度與優化器狀態的記憶體)、[3.6 QLoRA](../01-transformer-and-prompt/03-finetuning-and-lora.md#36-qlora-把凍結的-w-壓成-4-bit讓-24gb-單卡也能微調-7b-等級的模型)；模組一 [`07_huggingface.ipynb`](../../modules/module-01-llm-local/07_huggingface.ipynb)。

---

## 0. 知識地圖

由上往下讀。前三節教你看懂「模型」，第 4 節看懂「顯卡」，第 5、6 節把兩邊接起來：算出要多少顯存。

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontFamily':'Noto Sans TC, Helvetica, Arial, sans-serif','fontSize':'15px','primaryColor':'#FFFFFF','primaryTextColor':'#051C2C','primaryBorderColor':'#051C2C','lineColor':'#7A8B99','secondaryColor':'#F0F3F7','tertiaryColor':'#F0F3F7','clusterBkg':'#F7F9FB','clusterBorder':'#C5CED6','edgeLabelBackground':'#FFFFFF'}}}%%
flowchart TB
    subgraph 模型["模型這一側"]
        A["1 拆解模型名稱<br/>家族、尺寸、版本、格式"] --> B["2 讀模型頁<br/>config.json、Files、Model tree"]
        B --> C["3 比較與挑選<br/>先篩條件，再用自己的題目測"]
    end
    subgraph 硬體["顯卡這一側"]
        D["4 讀規格表<br/>顯存、頻寬、算力、架構"]
    end
    C --> E["5 顯存裡放了什麼<br/>推理三塊、訓練六塊"]
    D --> E
    E --> F["6 估算公式<br/>＋ 互動計算機"]
    classDef key fill:#051C2C,stroke:#051C2C,color:#FFFFFF
    class F key
```

只記一句話也行：**能不能跑看顯存，跑多快看頻寬，訓練多快看算力。**

---

## 1. 拆解模型名稱：一個名字通常由五段組成

模型名稱看起來很亂，但大多數都能拆成這五段，每一段回答一個問題：

```text
Qwen3 - 30B-A3B - Instruct - 2507 - FP8
 │        │          │         │      └─ 5. 檔案格式／精度：怎麼存的、要什麼工具跑
 │        │          │         └──────── 4. 版本日期：2025 年 7 月更新版
 │        │          └────────────────── 3. 訓練到哪一步：基座、對話、推理
 │        └───────────────────────────── 2. 尺寸：300 億參數，每次只用 30 億
 └────────────────────────────────────── 1. 家族與世代：阿里巴巴的 Qwen 第 3 代
```

### 1.1 家族與世代

`Qwen3`、`Llama-3.1`、`gemma-3`、`gpt-oss`、`DeepSeek-V3` 是「誰做的、第幾代」。同一代的不同尺寸共用同一套架構和訓練方法，所以**比較模型時先比同一代**。世代之間差很多：新一代的 8B 常常打贏上一代的 14B。

### 1.2 尺寸：B 是十億個參數

| 寫法 | 意思 | 例子 |
|---|---|---|
| `7B`、`8B` | 70 億、80 億個參數（billion） | `Qwen2.5-7B`、`Llama-3.1-8B` |
| `0.5B`、`500M` | 5 億個參數（M 是 million，百萬） | `Qwen2.5-0.5B` |
| `30B-A3B` | **MoE**（混合專家）：總共 300 億，每個 token 只啟用 30 億 | `Qwen3-30B-A3B` |
| `8x7B` | 舊式 MoE 寫法：8 個專家，每個約 7B 大小（總數不是 56B，因為共用部分只算一次） | `Mixtral-8x7B` |

參數就是模型裡的一個個數字（權重）。**參數量決定兩件事：要多少顯存、大概多聰明。** 每個參數用 16-bit 存時佔 2 byte，所以 8B 模型光權重就要 8 × 2 ＝ 16GB；這個乘法是後面所有估算的起點。

MoE 要特別注意：**顯存看總參數，速度看啟用參數。** `30B-A3B` 要放得下 30B 的權重，但每生成一個 token 只算 3B，所以跑起來的速度接近 3B 模型（第 6.3 節有算式）。

### 1.3 訓練到哪一步：Base、Instruct、Thinking

第 1 章 1.9 節講過，一個聊天模型要練三步：預訓練（學接龍）→ 指令微調（學聽話）→ 偏好對齊（學得體）。名稱裡的後綴，就是告訴你它練到第幾步：

| 後綴 | 練到哪 | 拿來做什麼 |
|---|---|---|
| `-Base`、`-pt`，或什麼都沒寫的舊模型 | 只做完預訓練 | 自己微調的起點。直接拿來聊天，它只會接著你的話往下寫 |
| `-Instruct`、`-Chat`、`-it` | 指令微調＋對齊 | 聊天、問答、寫程式，**新手要找的就是這個** |
| `-Thinking`、`R1`、`-reasoning` | 再用強化學習練出「先想再答」 | 數學、程式、多步推理；回答前會先輸出一長段思考，比較慢也比較貴 |
| `-Distill-Qwen-7B` | 用大模型的回答去教一個小模型（蒸餾） | 想要推理能力但只有小顯卡；名稱後半是「學生」的底子 |

**最容易踩的坑：同一個字在不同家族意思不一樣。** `Qwen2.5-7B` 是基座，對話版叫 `Qwen2.5-7B-Instruct`；但到了 Qwen3，`Qwen3-8B` 本身就是對話版，基座反而另外叫 `Qwen3-8B-Base`。之後 2507 版又把「想」和「不想」拆成 `-Instruct-2507` 與 `-Thinking-2507` 兩個模型。所以**名字只當線索，最後以 model card 寫的為準**。Ollama 上的預設標籤多半是對話版，不用擔心這一點。

另外還有專門用途的變體：`-Coder`（寫程式）、`-Math`（數學）、`-VL`（看得懂圖，vision-language）、`-Embedding`（不生成文字，只把文字變向量，給 RAG 用，見第 4 章）。

### 1.4 版本日期與 context 長度

- `2507`、`0528`：同一個模型的改版日期，例如 `DeepSeek-R1-0528` 是 2025 年 5 月 28 日版。挑最新的就對了，除非你要重現別人的實驗。
- `128K`、`-1M`：context 上限，模型一次最多能讀多少 token。注意這是「能讀」，不是「讀得好」，也不是「你的卡放得下」：context 越長，KV cache 越大（第 5.1 節）。

### 1.5 檔案格式與精度：同一個模型的不同「壓縮檔」

同一個模型常常有一整排變體，差別只在**權重用幾個 bit 存、給哪個工具跑**。量化（quantization）就是把每個權重從 16 bit 壓成 8 bit、4 bit，檔案變小、品質略降。

| 你看到的字 | 是什麼 | 誰在用 |
|---|---|---|
| `BF16`、`FP16`、`safetensors` | 原始精度，每個參數 2 byte | Hugging Face 預設；transformers 載入、微調都從這裡開始 |
| `FP8`、`INT8` | 每個參數 1 byte | vLLM 這類 GPU 推理引擎；FP8 要 RTX 40、L4、H100 以後的卡才有硬體加速 |
| `GGUF` | llama.cpp 的單一檔案格式，裡面再分很多量化等級 | Ollama、LM Studio；可以一部分放 GPU、一部分放 CPU |
| `Q4_K_M`、`Q8_0`、`Q5_K_M` | GGUF 的量化等級：Q 後的數字約等於 bit 數；`K` 是分組量化法；`S/M/L` 是小中大，越大越多重要的層保留高精度 | **`Q4_K_M` 是品質與大小的甜蜜點**，Ollama 預設多半是它 |
| `AWQ`、`GPTQ` | GPU 專用的 4-bit 格式 | vLLM |
| `bnb-4bit`、`NF4` | bitsandbytes 的 4-bit | QLoRA 微調（第 3 章 3.6） |
| `MLX` | Apple 晶片的格式 | Mac 上的 MLX、LM Studio |
| `MXFP4` | 新的 4-bit 浮點格式 | gpt-oss 原生就用它發佈 |

**經驗法則：Q8 幾乎無損，Q4_K_M 掉一點點，Q3 以下開始明顯變笨。** 寧可選小一號的模型用 Q4_K_M，也不要大模型硬壓到 Q2。

---

## 2. 讀模型頁：四個地方看完就夠

### 2.1 Hugging Face 模型頁

一個模型頁有很多資訊，新手只要看這四個地方：

1. **Model card（首頁那篇說明）**：最上面通常寫了這是 Base 還是 Instruct、支援哪些語言、context 多長、建議的推理參數（temperature 之類）。往下找 **License**：Apache-2.0、MIT 可以商用，自訂授權（Llama、Gemma）要讀條款，gated 模型要先按同意才能下載。
2. **右側欄的 Model size 與 Tensor type**：例如 `8.19B params`、`BF16`。這兩個數字相乘就是權重大小（8.19B × 2 byte ≈ 16GB）。
3. **Files and versions 分頁**：
   - `config.json`：架構藍圖，不到 1KB。估 KV cache 要的數字全在這裡（第 6.2 節）。
   - `model-00001-of-00004.safetensors`…：權重本體，所有分片加起來就是下載大小。
   - `tokenizer_config.json`：裡面的 `chat_template` 決定對話要怎麼拼成一串 token（第 3 章 3.7 說明用錯模板的後果）。
4. **右側欄的 Model tree**：這個模型的家譜。往上看 **Base model** 知道它從誰微調來；往下看 **Quantizations** 能找到別人做好的 GGUF、AWQ 版本，**Finetunes** 和 **Adapters** 是別人在它上面再訓練的版本。想找某個模型的 Q4 版，從這裡點進去最快。

下載數和愛心數只代表熱門，不代表品質，也不代表適合你的任務。

### 2.2 config.json：估顯存要抄的六個數字

```jsonc
{
  "num_hidden_layers": 36,        // 層數 L：Transformer 疊幾層
  "hidden_size": 4096,            // 寬度 h：每個 token 的向量有多長
  "num_attention_heads": 32,      // 注意力頭數
  "num_key_value_heads": 8,       // KV 頭數：比上一行少，代表用了 GQA，KV cache 省 4 倍
  "head_dim": 128,                // 每個頭的寬度；沒寫的話是 hidden_size ÷ num_attention_heads
  "vocab_size": 151936,           // 詞表大小
  "max_position_embeddings": 40960,
  "torch_dtype": "bfloat16"
}
```

上面是 Qwen3-8B 的 config（節錄）。MoE 模型還會多出 `num_experts`（專家數）和 `num_experts_per_tok`（每個 token 用幾個專家）。計算機的「架構參數」欄位，就是照這幾個名字一格一格對應。

### 2.3 Ollama 模型頁

Ollama 頁面簡單很多：一排**標籤（tag）**，每個標籤旁邊直接寫好檔案大小。

```bash
ollama pull qwen3:8b              # 預設標籤，通常是 Q4_K_M，約 5GB
ollama pull qwen3:8b-q8_0         # 指定量化等級
ollama ps                         # 看模型載入後實際佔多少、有沒有被拆到 CPU
```

兩個要注意的地方。第一，`latest` 和不帶完整名稱的標籤會被官方改指向，第 1 章 1.10 舉過 `deepseek-r1:8b` 從 Llama distill 被換成 Qwen3 版的例子；要重現結果就寫完整標籤。第二，**頁面上的檔案大小只是權重**，實際顯存還要加上 KV cache；`ollama ps` 的 PROCESSOR 欄若顯示 `48%/52% CPU/GPU`，代表放不下、被拆到 CPU 了，速度會掉一個數量級。

---

## 3. 比較與挑選：先用條件刪，再用自己的題目比

模型多到看不完，排行榜分數又一直被刷新。實務上用三步，比追榜單可靠：

**第一步：用硬條件刪。** 這幾個條件一個不合就淘汰，不用比分數：

| 條件 | 問自己 |
|---|---|
| 授權 | 要商用嗎？這個尺寸的 LICENSE 允許嗎？ |
| 硬體 | 用第 6 節或計算機算，我的卡放得下嗎？ |
| 語言 | 要處理繁體中文嗎？model card 有列中文嗎？ |
| 能力 | 需要看圖（VL）、呼叫工具（tool calling）、長 context 嗎？ |
| 類型 | 要的是 Instruct、Thinking，還是 Embedding？ |

**第二步：同一代、同尺寸級距內看公開評測。** 排行榜只拿來縮小範圍，不要拿來決定。不同家族自己報的分數，測試條件常常不同，不能直接比；模型也可能在訓練時看過考題。

**第三步：用你自己的 20 題比。** 把真實會遇到的問題寫成 20 題，每個候選模型都跑一遍，並排看。模組二的 [`06_eval_prompts.ipynb`](../../modules/module-02-prompt-structured/) 和第 11 章的評估方法，就是把這一步做成可重複的流程。

挑尺寸的經驗法則：**先用放得下的最大 Q4_K_M 模型試；夠用就往小換，省顯存也變快；不夠用再考慮換大或微調。**

---

## 4. 讀顯卡規格表：只有四個數字重要

規格表上的數字很多，跟 LLM 有關的只有這四個：

| 規格 | 白話 | 決定什麼 | 怎麼看 |
|---|---|---|---|
| **顯存**（VRAM，GB） | 顯卡自己的記憶體 | **能不能跑**。放不下就跑不了，或被拆到 CPU 變超慢 | 越大越好，最重要 |
| **記憶體頻寬**（GB/s） | 每秒能從顯存搬多少資料 | **聊天時一個字一個字吐的速度** | 同樣顯存下，頻寬高的生成快 |
| **Tensor Core 算力**（TFLOPS） | 專門做矩陣乘法的電路，每秒能算幾兆次 | **訓練快不快**、讀長 prompt 快不快 | 看 BF16／FP16 那一欄，不要看稀疏（sparsity）加倍後的數字 |
| **架構世代** | Turing、Ampere、Ada、Hopper、Blackwell | **支援哪些精度** | 見下表 |

### 4.1 CUDA Core、Tensor Core、CUDA 到底差在哪

- **CUDA Core**：GPU 裡的通用小計算單元，數量動輒上萬。打遊戲、一般運算用它。**對 LLM 來說，這個數字不用看**，因為 LLM 幾乎全是矩陣乘法，主要靠 Tensor Core。
- **Tensor Core**：專門算「小矩陣乘小矩陣」的硬體，用低精度（BF16、FP8、FP4）算，速度是 CUDA Core 的好幾倍。規格表上的 AI TFLOPS 就是它的算力。
- **CUDA**：不是硬體，是 NVIDIA 的軟體平台，PyTorch 透過它指揮 GPU。你要處理的只有一件事：**顯卡驅動要夠新**。用 `nvidia-smi` 看右上角的 `CUDA Version`，那是驅動最高支援的版本，要大於等於 PyTorch 安裝時選的 CUDA 版本（例如 `cu126`）。PyTorch 的 wheel 已經自帶 CUDA 執行環境，通常不必另外安裝 CUDA Toolkit。

### 4.2 架構世代決定你能用哪些精度

| 世代 | 代表卡 | BF16 | FP8 | FP4 | 備註 |
|---|---|---|---|---|---|
| Turing | RTX 20 系列、**Colab 免費版的 T4** | 否 | 否 | 否 | 訓練要改用 FP16；也不支援 FlashAttention 2 |
| Ampere | RTX 30 系列、A100 | 是 | 否 | 否 | 本課 notebook 的最低舒適線 |
| Ada Lovelace | RTX 40 系列、L4 | 是 | 是 | 否 | |
| Hopper | H100、H200 | 是 | 是 | 否 | 資料中心卡 |
| Blackwell | RTX 50 系列、B200 | 是 | 是 | 是 | |

本課 notebook 寫的 `bf16=True`、`dtype=torch.bfloat16`，在 T4 上會報錯或退回很慢的模擬，要改成 FP16。

### 4.3 Mac 的統一記憶體

Apple 晶片的 CPU 和 GPU 共用同一塊記憶體（unified memory），所以 64GB 的 Mac 可以載入 24GB 顯卡放不下的模型。兩個限制：macOS 預設只讓 GPU 用到大約三分之二到四分之三；而且沒有 CUDA，要用 Ollama、LM Studio 或 MLX，本課的微調 notebook 跑不了。速度則看頻寬：M4 Pro 約 273 GB/s，只有 RTX 4090 的四分之一左右。

---

## 5. 顯存裡到底放了什麼

**本節結論：推理時顯存放三樣東西，訓練時放六樣，而訓練多出來的那幾樣，加起來常常是權重本身的好幾倍。**

先用一個比喻：把模型想成一位考生在考場作答。

- **權重**是他腦袋裡的知識，一定要整份帶進考場。
- **KV cache** 是他讀題時在草稿紙上畫的重點，題目越長、草稿越多。
- 如果是在**上課學習**（訓練），他還得準備：**梯度**（每題錯在哪、該往哪改的批改紀錄）、**優化器狀態**（Adam 替每個知識點記的「最近改得多猛、方向穩不穩」兩本筆記）、**activation**（解題的每一步中間過程都要留著，對答案時才能一步步倒推回去）。

### 5.1 推理（聊天）：三塊

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontFamily':'Noto Sans TC, Helvetica, Arial, sans-serif','fontSize':'15px','primaryColor':'#FFFFFF','primaryTextColor':'#051C2C','primaryBorderColor':'#051C2C','lineColor':'#7A8B99','secondaryColor':'#F0F3F7','tertiaryColor':'#F0F3F7','clusterBkg':'#F7F9FB','clusterBorder':'#C5CED6','edgeLabelBackground':'#FFFFFF'}}}%%
flowchart LR
    subgraph 推理["推理時的顯存"]
        W["權重<br/>參數量 × 每個參數幾 byte<br/>固定大小"]
        K["KV cache<br/>隨 context 長度<br/>與同時請求數成長"]
        O["執行開銷<br/>驅動、暫存區<br/>約 1GB"]
    end
    classDef key fill:#051C2C,stroke:#051C2C,color:#FFFFFF
    class W key
```

1. **權重**：整個模型，大小固定。這是最大的一塊，量化就是在縮它。
2. **KV cache**：模型每讀一個 token，就在每一層存下這個 token 的 Key 和 Value 向量（第 1 章 1.6 的 attention），之後生成新字時直接拿來用，不用重算前面。代價是**它跟 context 長度成正比**：8K 時還很小，128K 時可能比權重還大。同時服務多個使用者，每人各一份。
3. **執行開銷**：CUDA 驅動、矩陣運算的暫存區，經驗上抓 1GB。

### 5.2 訓練：六塊

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontFamily':'Noto Sans TC, Helvetica, Arial, sans-serif','fontSize':'15px','primaryColor':'#FFFFFF','primaryTextColor':'#051C2C','primaryBorderColor':'#051C2C','lineColor':'#7A8B99','secondaryColor':'#F0F3F7','tertiaryColor':'#F0F3F7','clusterBkg':'#F7F9FB','clusterBorder':'#C5CED6','edgeLabelBackground':'#FFFFFF'}}}%%
flowchart LR
    subgraph 跟參數量成正比["跟「要訓練的參數量」成正比"]
        W["權重<br/>2 byte／參數"]
        G["梯度<br/>2 byte／參數"]
        S["優化器狀態<br/>12 byte／參數"]
    end
    subgraph 跟資料量成正比["跟「batch × 長度」成正比"]
        A["activation<br/>前向的中間結果"]
        L["logits<br/>對整個詞表的分數"]
    end
    O["執行開銷<br/>約 1GB"]
    classDef key fill:#051C2C,stroke:#051C2C,color:#FFFFFF
    class S key
```

| 項目 | 每個參數佔多少 | 為什麼要存 |
|---|---|---|
| 權重（BF16） | 2 byte | 前向計算要用 |
| 梯度（BF16） | 2 byte | 反向傳播算出「每個參數該往哪調」 |
| 優化器狀態 | 12 byte | Adam 為每個參數存兩份移動平均（動量與平方，各 4 byte），再加一份 FP32 精度的主權重（4 byte），避免小更新在 BF16 下被捨入掉 |
| **合計** | **16 byte** | 全量微調時，每個參數都要付這 16 byte |

所以**全量微調的顯存約是推理的 8 倍**：8B 模型推理的權重 16GB，全量微調光這三項就要約 125GB，一張消費級卡放不下。這是 DeepSpeed ZeRO 論文（Rajbhandari et al., 2020）裡的標準算法。

另外兩項跟參數量無關，跟你餵的資料量有關：

- **activation**：前向計算每一層的中間結果。反向傳播要從最後一層倒推回第一層，所以每一層的中間值都得留著。它跟 batch size × 序列長度 × 寬度 × 層數成正比。**gradient checkpointing** 是用時間換空間：每層只留輸入，反向時再重算一次，activation 大幅縮小，代價是慢兩到三成。
- **logits**：最後一層對詞表裡每一個 token 都打一個分數。Qwen 的詞表有 15 萬個 token，每個位置就是 15 萬個數字；算 loss 時這些數字還會同時存在好幾份（BF16 原本、FP32 副本、softmax 結果、梯度）。序列一長，它常常比 activation 還大。

### 5.3 LoRA 與 QLoRA 省在哪

第 3 章 3.4、3.6 節的結論，放進這個框架就很好懂：

- **LoRA**：原本的權重凍結，只訓練旁邊新加的一小組參數（通常不到總數的 1%）。梯度和優化器狀態那 14 byte 只要為這 1% 付，權重本身照樣 2 byte。
- **QLoRA**：連凍結的權重也壓成 4-bit（NF4），從 2 byte 變成約 0.5 byte。

用 Qwen3-8B、每筆 1024 token、batch 1、開 gradient checkpointing 實際算一次（計算機的結果）：

| 方法 | 權重 | 梯度＋優化器 | activation＋logits | 開銷 | 合計 | 哪張卡放得下 |
|---|---|---|---|---|---|---|
| 全量微調 | 15.3 | 106.8 | 2.4 | 1.0 | **約 125GB** | 2 張 80GB 的 H100 以上 |
| LoRA（r=16） | 15.3 | 0.7 | 2.4 | 1.0 | **約 19GB** | 24GB（RTX 4090） |
| QLoRA（r=16） | 5.7 | 0.7 | 2.4 | 1.0 | **約 10GB** | 12GB（RTX 3060）勉強、16GB 舒服 |

這張表跟第 3 章 3.6 節引用的估算表（7B LoRA 16GB、QLoRA 4-bit 6GB）方向一致；那張表假設的序列比較短，也沒把 logits 算進去，所以數字小一點。**估算值會因為長度、batch、工具而差一兩成到一倍，拿來判斷「哪個等級的卡」就好，不要拿來精算。**

---

## 6. 估算公式

### 6.1 權重

```text
權重（GB）＝ 參數量（B）× 每個參數的 bit 數 ÷ 8
```

| 精度 | 每個參數的 bit 數 | Qwen3-8B 權重 |
|---|---|---|
| BF16 | 16 | 15.3 GB |
| Q8_0 | 約 8.5 | 8.1 GB |
| Q4_K_M | 約 4.85 | 4.6 GB |

GGUF 的 bit 數不是整數，因為每一組權重還要存縮放係數，而且 `K_M` 會讓少數重要的層用比較多 bit。

### 6.2 KV cache

```text
KV cache（byte）＝ 2 × 層數 × KV 頭數 × head_dim × context 長度 × 同時請求數 × 每個數字幾 byte
                    └ K 和 V 各一份
```

Qwen3-8B（36 層、8 個 KV 頭、head_dim 128）在 16-bit 下：

| context | KV cache |
|---|---|
| 8K | 1.1 GB |
| 32K | 4.5 GB |
| 128K | 18 GB，比 Q4_K_M 的權重大四倍 |

這也是為什麼 config 裡 `num_key_value_heads` 比 `num_attention_heads` 少的模型（GQA，grouped-query attention）比較省：Qwen3-8B 有 32 個注意力頭，卻只存 8 組 KV，KV cache 直接變成四分之一。

### 6.3 生成速度的天花板

聊天時每生成一個 token，GPU 都要把（啟用的）權重從顯存完整讀一遍。讀資料比算數慢，所以速度上限由頻寬決定：

```text
每秒 token 數 ≲ 記憶體頻寬（GB/s）÷ 每個 token 要讀的 GB 數（啟用權重 ＋ KV cache）
```

| 模型（Q4_K_M、8K context） | RTX 4090（1008 GB/s） | RTX 4060 Ti 16GB（288 GB/s） |
|---|---|---|
| Qwen3-8B（每個 token 讀約 5.8GB） | 上限約 163 token/秒 | 上限約 47 token/秒 |
| Qwen3-32B（約 20.5GB） | 上限約 46 token/秒 | 放不下 |
| Qwen3-30B-A3B（MoE，只讀啟用的約 2.8GB） | 上限約 355 token/秒 | 放不下 |

實際速度通常只有上限的一半到七成多。這張表說明了兩件事：顯存一樣是 16GB，4060 Ti 生成比 4080 慢一大截，因為頻寬只有四成；MoE 模型顯存吃得跟 32B 一樣多，速度卻像 3B。

### 6.4 留餘裕

估出來的總量**不要超過可用顯存的 85%**。估算公式沒算到的東西不少：不同推理引擎的暫存區、記憶體碎片、桌面環境自己佔掉的 0.5～1GB。本課 Lab 6 是一個例子：0.5B 模型 LoRA 微調、batch 8、每筆約 80 token，實測 GPU 峰值 4.5GB（notebook 以 10⁹ byte 計，換成計算機的單位約 4.2GB），計算機估約 3.7GB，低估一成多；模型越小，這種固定開銷佔的比例越大。

---

## 7. 用計算機算一次

打開同資料夾的 **[vram-calculator.html](vram-calculator.html)**（下載後用瀏覽器直接開，不需要網路）：

1. **選模型**：預設有本課用到的 Qwen2.5、Qwen3、Llama 3.1 共 9 個；展開「架構參數」可以照任何模型的 `config.json` 填成自訂模型。
2. **選要做什麼**：推理、QLoRA、LoRA、全量微調。推理要選量化格式和 context 長度；訓練要選序列長度、batch、LoRA rank。
3. **選硬體**：常見的消費級卡、Colab T4、雲端卡和 Mac；也可以自己填顯存與頻寬。

畫面會顯示一條堆疊長條（每種顏色是第 5 節的一塊）、一條虛線標出可用顯存、每一項的白話說明和公式明細；推理時另外算生成速度上限；放不下時列出可以怎麼縮。

建議做這三個練習：

1. 選 Qwen3-8B、Q4_K_M、你自己的卡，把 context 從 8K 拉到 128K，看 KV cache 什麼時候超過權重。
2. 同一張 24GB 的卡，比較 Qwen3-32B 和 Qwen3-30B-A3B 的顯存與速度上限，說明 MoE 的取捨。
3. 選 Qwen2.5-7B、QLoRA，把「每筆資料長度」從 512 拉到 4096，看是哪一塊在長；再關掉 gradient checkpointing 比較。

---

## 8. 常見誤解

- **「context 寫 128K，我就能丟 128K 進去。」** 模型能讀，不代表你的卡放得下那麼大的 KV cache；Ollama 的預設 `num_ctx` 只有 4096，超過的部分會被截掉（見第 1 章 [1.8](../01-transformer-and-prompt/01-how-llms-work.md#18-模型是無狀態的函數記得對話靠每次重送整段歷史)）。
- **「8B 模型要 8GB 顯存。」** 8B 是參數數量，不是 GB。BF16 要 16GB，Q4_K_M 約 5GB，再加上 KV cache。
- **「CUDA Core 越多越快。」** 對 LLM，看頻寬（生成）和 Tensor Core 算力（訓練）。
- **「MoE 30B 比較小，因為只用 3B。」** 速度像 3B，顯存還是要放滿 30B。
- **「量化到 2-bit 就能跑 70B 了。」** 跑得動，但常常比同顯存的 14B Q4 還笨。
- **「模型名字一樣就是同一個東西。」** 看清楚 Base 還是 Instruct、哪個日期版、哪種格式；Ollama 標籤也可能被改指向。

---

## 延伸閱讀

- Rajbhandari et al.（2020）〈ZeRO: Memory Optimizations Toward Training Trillion Parameter Models〉，arXiv:1910.02054：「混合精度 Adam 每個參數 16 byte」的出處
- Korthikanti et al.（2022）〈Reducing Activation Recomputation in Large Transformer Models〉，arXiv:2205.05198：activation 每層每 token 約 34·h byte 的估法
- Dettmers et al.（2023）〈QLoRA: Efficient Finetuning of Quantized LLMs〉，arXiv:2305.14314：NF4 與 double quantization
- Hugging Face 文件〈Model memory anatomy〉：訓練時顯存各部分的實測拆解
- llama.cpp 的 quantize 說明：各 GGUF 量化等級的大小與品質比較

---

<sub>© 2026 桑尼資料科學 版權所有。本教材以 [MIT License](../../LICENSE) 釋出，轉載、改編請保留此聲明。</sub>
