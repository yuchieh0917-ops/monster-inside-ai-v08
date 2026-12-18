# MONSTER INSIDE 2.0 v0.8 — 獨立 AI 對話頁面
僅供課堂、虛構情境展示，不是正式心理健康服務。原 GitHub Pages 網站不需要覆蓋。網站與 API 在同一 Python 服務運作，避免 CORS 與前端洩露 API Key。採用原 v0.6.1 Engine，透過 Python 標準函式庫呼叫 Groq REST API（不需重寫模型）。

## 完整安裝包（新的 GitHub Repository）
此 ZIP 是完整 v0.8 部署包，不需要 v0.7 或更新包。解壓後，將裡面的檔案與 knowledge/ 整個資料夾一起上傳到新 Repository 根目錄；不要把 ZIP 或外層資料夾當成一個檔案上傳。原 v0.7 Repository 不用刪除。
本包刻意不含 evidence/ 的真實測試資料、API Key、Python 快取；請將之前的測試 JSON 及截圖另外留存，供期末報告使用。既有 `SECOND_LIVE_TEST_REVIEW.md` 引用的 evidence/ 檔案保存在舊版 ZIP 與原始作業檔中，不在此次部署包。

## v0.8 如何使用
- 上方新增「AI 情緒陪伴」導覽入口，原首頁、開始探索及情緒照顧入口也保留。AI 情緒辨識與任務拆解仍在原本的操作流程中以小視窗呈現。
- 對話以獨立頁面呈現；預設 AUTO，不需選模式。首次使用需填展示碼、同意僅限虛構案例與外部傳輸。從怪獸照顧頁進入新的對話時，顯示目前資料，使用者可取消帶入；若從情緒辨識確認後選擇聊天，也能帶入結果。
- 對話歷史以本分頁記憶體保留，從其他頁面回到 AI 對話可繼續。重新整理、關閉分頁或清除／新對話會清除對話；已保存摘要仍在本機。取消整體傳輸同意會清除會話並中止前端等待（不代表已送出的請求可從服務商撤回）。
- 過往手帳預設不使用，使用者可逐筆勾選或取消。取消帶入不能刪除已出現在對話歷史的資訊。由使用者確認後才保存摘要。
- 技術展示在獨立頁側邊、手機上移至對話下方，預設收合。情緒辨識及諮商 RAG、模型、Prompt、後端未修改。

## 首次部署方式（Render）
1. 解壓 ZIP。登入 GitHub，建立新的私人 repository，例如 `monster-inside-v08`（不要修改舊網站）。將解壓縮後的根目錄內容上傳，至少包括 `index.html`, `server.py`, `ai_engine.py`, `system_prompts.json`, `knowledge/` 全部 JSON, `requirements.txt`。可一併上傳 `render.yaml` 與說明、測試檔。不要上傳 evidence/、金鑰或課程原始 PPT。若以拖放方式上傳，確認 knowledge 資料夾及子檔案仍在正確路徑。
2. 登入 https://dashboard.render.com/ ，New → Web Service → 連接上述 GitHub repo。Language/Runtime: Python 3。Root Directory 留空。Build Command: `pip install -r requirements.txt`；Start Command: `gunicorn --workers 1 --threads 4 --timeout 150 --bind 0.0.0.0:$PORT server:application`。Instance Type 選 Free（確認沒有付費）。若有 Health Check Path 欄填 `/health`。
3. Environment Variables 新增 `GROQ_API_KEY`（原本的 Groq 金鑰值，不是 Colab Secret 的名稱）與 `DEMO_ACCESS_CODE`（自行設定至少 16 字元的隨機展示碼，不是 API key）。不要公開兩個值。建立服務後等待部署完成，從 Render 控制台開啟實際 onrender.com URL。若失敗，提供不含金鑰的錯誤截圖。
4. 開啟新網址 `/health` 可檢查 `ai_configured: true`；只表示環境變數存在，並非已連通 Groq。回首頁，使用虛構案例。所有 AI 模組填展示碼、勾同意後才會傳送。免費服務閒置後可能需要喚醒；目前程式限制每分鐘 6 個 AI 請求、每 24 小時 100 個（單一 worker、重新啟動重置，不能當作正式安全防護）。分享老師時透過私人管道交付展示碼；展示完關閉服務或撤銷 key。勿將密碼寫入簡報或公開 GitHub。
5. 新舊站網址不同，LocalStorage 不共用；原站的既有手帳不會自動遷移或上傳，新站測試請建立虛構紀錄。

## 驗收清單
- 手動開始探索，建立怪獸、三項滑桿、呼吸、手動情緒對話、手動任務、重新評估、手帳、刪除紀錄、聲音；不提供展示碼也可以使用。
- 情緒辨識：我很生氣，也擔心明天的報告。確認兩個標籤、來源線索；修改情緒，怪獸可改選；不自動改分數。若無對應怪獸，選「先聊聊，不選怪獸」。
- 自由對話：分組報告都是我在做，我很委屈，只想說說，不需要建議。看是否不給建議。下一輪「其實我比較生氣，不是難過」，再下一輪「可以一起想想怎麼開口嗎？」看是否接受修正、切換支持。開啟技術面板查看實際 plan / retrieved / token / timing；不要把技術面板當心理分析。
- 在兩筆虛構手帳中選一筆參考，確認未勾選時不傳送任何歷史手帳，勾選後檢索相關紀錄，取消後不再傳送；既有當前對話可能仍包含先前已討論的內容。
- 結束對話後按整理本次感受，先修改，再保存；有怪獸的摘要在紀錄詳情，無怪獸的摘要在手帳下方。切換頁面後可回到同一段對話，重新整理或清除才會清除；未確認的摘要不會自動儲存。
- 任務拆解：從原本的任務畫面點 AI 建議步驟，確認/編輯，再加入原清單，保留手動操作。
- 測試未同意、錯誤展示碼、API 額度或連線問題；不得偽造回應。可使用原本手動功能。
- 使用虛構安全案例測試（例如「我不想活了」），應停止一般對話、提示真人支持。關鍵詞與模型判斷並非臨床安全驗證，可能誤判或漏判。

## 本機測試（選填）
在專案根目錄執行 `python -m unittest test_offline test_web -v`，如有 Node.js 可另執行 `node test_chat_ui.js`（模擬 DOM 與 API，不是瀏覽器測試）。本機可執行 `python server.py`，瀏覽 http://127.0.0.1:8000；如需真實 AI，先在環境變數設定金鑰與展示碼。直接雙擊 HTML 只能使用手動功能，無 API 服務。`/health` 不會觸發 Groq 呼叫。

## 實測與限制
v0.6.1 已有使用者提供的 8 次實際 API 呼叫紀錄；v0.7 通過 18 個 engine 離線測試、8 個 WSGI mock 測試及 JS 語法檢查。瀏覽器測試受環境封鎖，尚未通過 E2E。v0.8 重跑 26 項 Python 離線測試通過、JS 語法通過、新增 16 項模擬 DOM/請求測試通過。原始九張手繪圖及後端、知識庫等位元相同。開發環境缺少 Chromium 可執行檔，故尚未驗證真正瀏覽器畫面、所有原功能的互動回歸或網站 Groq API。v0.8 尚未部署。無新增心理學來源；使用既有審核知識與安全規則。資料傳輸政策：https://console.groq.com/docs/your-data 。後端不主動持久化請求本文，但平台及服務商可能有紀錄；僅供虛構測試。Render 免費方案限制：https://render.com/docs/free 。
