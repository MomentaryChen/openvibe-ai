/** Connection hints shown in admin UI. */

export const PROXY_HINT =
  "請求經 /admin/api/proxy 轉發；預設目標為 http://127.0.0.1:8088（Docker gateway）。";

export const LOCAL_BACKEND_HINT =
  "若僅本機 uvicorn，請在 apps/admin/.env.local 設定 ADMIN_BACKEND_URL=http://127.0.0.1:8000";
