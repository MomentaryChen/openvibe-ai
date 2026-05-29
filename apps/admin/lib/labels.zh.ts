/** Traditional Chinese copy for admin UI. */

export const labels = {
  appName: "OpenVibe",
  appTitle: "營運後台",
  nav: {
    overview: "營運總覽",
    recommendations: "推薦紀錄",
    data: "資料",
    pois: "POI 目錄",
    import: "開放資料同步",
    cache: "快取管理",
    advanced: "進階",
    recommendDebug: "推薦除錯",
    prompts: "Prompt",
    settings: "系統設定",
  },
  actions: {
    refresh: "重新整理",
    save: "儲存",
    cancel: "取消",
    confirm: "確認",
    logout: "登出",
    copy: "複製",
    dryRun: "預覽同步（Dry-run）",
    triggerImport: "執行同步",
    clearAll: "清空全部",
    purgeExpired: "清除過期",
    testLlm: "測試 LLM 連線",
    runRecommend: "執行推薦",
  },
  login: {
    title: "登入營運後台",
    hint: "請輸入與 repo 根目錄 .env 中 ADMIN_API_KEY 相同的金鑰。",
    proxyHint: "API 經由本機 Next proxy 轉發至 ai-engine（預設 http://127.0.0.1:8088）。",
    apiKeyLabel: "Admin API Key",
    submit: "登入",
    submitting: "登入中…",
  },
  status: {
    ok: "可推薦",
    degraded: "部分異常",
    down: "無法推薦",
    loading: "載入中…",
  },
  settings: {
    thirdPartyLimits: "第三方 API 呼叫限制",
    limitsHint:
      "限制儲存在 PostgreSQL（third_party_limits_config），重啟後仍有效。0 表示完全停用該配額。",
    limitsSaved: "已儲存第三方呼叫限制",
  },
  import: {
    confirmWord: "IMPORT",
    confirmTitle: "確認執行全量同步",
    confirmDesc:
      "此操作會刪除現有全部 POI 並以政府開放資料覆寫。請先完成 Dry-run 預覽。",
    running: "同步進行中…",
  },
} as const;

export type NavItem = {
  href: string;
  label: string;
};

export const navGroups: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "總覽",
    items: [
      { href: "/", label: labels.nav.overview },
      { href: "/recommendations", label: labels.nav.recommendations },
    ],
  },
  {
    title: "資料",
    items: [
      { href: "/pois", label: labels.nav.pois },
      { href: "/import", label: labels.nav.import },
    ],
  },
  {
    title: "快取",
    items: [{ href: "/cache", label: labels.nav.cache }],
  },
  {
    title: "進階",
    items: [
      { href: "/tools/recommend", label: labels.nav.recommendDebug },
      { href: "/prompts", label: labels.nav.prompts },
      { href: "/settings", label: labels.nav.settings },
    ],
  },
];
