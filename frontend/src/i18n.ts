import type { AppLanguage, Priority } from "./types";

// ─── Translations ────────────────────────────────────────────────────────────

const translations = {
  ko: {
    // App
    "app.title": "내 웹",

    // Navigation
    "nav.dashboard": "대시보드",
    "nav.calendar": "캘린더",
    "nav.todos": "할 일",
    "nav.categories": "카테고리",

    // Dashboard
    "dashboard.title": "대시보드",
    "dashboard.today": "오늘",
    "dashboard.todayEvents": "오늘의 일정",
    "dashboard.pendingTodos": "대기 중인 할 일",
    "dashboard.priorityCounts": "우선순위 현황",
    "dashboard.noEvents": "오늘 일정이 없습니다.",
    "dashboard.noTodos": "대기 중인 할 일이 없습니다.",

    // Calendar
    "calendar.title": "캘린더",
    "calendar.today": "오늘",
    "calendar.prevMonth": "이전 달",
    "calendar.nextMonth": "다음 달",
    "calendar.allDay": "종일",
    "calendar.noEvents": "일정이 없습니다.",
    "calendar.searchPlaceholder": "일정 제목·메모 검색...",
    "calendar.filterReset": "초기화",

    // Todo
    "todo.title": "할 일",
    "todo.new": "새 할 일",
    "todo.edit": "할 일 수정",
    "todo.titleLabel": "제목",
    "todo.category": "카테고리",
    "todo.priority": "우선순위",
    "todo.dueDate": "마감일",
    "todo.done": "완료",
    "todo.notDone": "미완료",
    "todo.all": "전체",
    "todo.search": "검색",
    "todo.searchPlaceholder": "할 일 검색...",
    "todo.filter": "필터",
    "todo.filterCategory": "카테고리",
    "todo.filterPriority": "우선순위",
    "todo.filterDone": "상태",
    "todo.filterDueFrom": "마감일 시작",
    "todo.filterDueTo": "마감일 종료",
    "todo.noResults": "결과가 없습니다.",
    "todo.deleteConfirm": "이 할 일을 삭제할까요?",
    "todo.deleteConfirmTitle": "할 일 삭제",
    "todo.delete": "삭제",
    "todo.cancel": "취소",
    "todo.save": "저장",
    "todo.create": "생성",
    "todo.update": "수정",
    "todo.markDone": "완료 처리",
    "todo.markNotDone": "미완료 처리",

    // Category
    "category.title": "카테고리",
    "category.new": "새 카테고리",
    "category.edit": "카테고리 수정",
    "category.name": "이름",
    "category.namePlaceholder": "카테고리 이름",
    "category.noCategories": "카테고리가 없습니다.",
    "category.deleteConfirm": "이 카테고리를 삭제할까요?",
    "category.deleteConfirmTitle": "카테고리 삭제",
    "category.delete": "삭제",
    "category.cancel": "취소",
    "category.save": "저장",
    "category.create": "생성",
    "category.update": "수정",

    // Event
    "event.title": "일정",
    "event.new": "새 일정",
    "event.edit": "일정 수정",
    "event.titleLabel": "제목",
    "event.category": "카테고리",
    "event.priority": "우선순위",
    "event.notes": "메모",
    "event.allDay": "종일",
    "event.startDate": "시작",
    "event.endDate": "종료",
    "event.noEvents": "일정이 없습니다.",
    "event.deleteConfirm": "이 일정을 삭제할까요?",
    "event.deleteConfirmTitle": "일정 삭제",
    "event.delete": "삭제",
    "event.cancel": "취소",
    "event.save": "저장",
    "event.create": "생성",
    "event.update": "수정",

    // Priority
    "priority.high": "높음",
    "priority.medium": "중간",
    "priority.low": "낮음",

    // Common
    "common.save": "저장",
    "common.cancel": "취소",
    "common.delete": "삭제",
    "common.edit": "수정",
    "common.create": "생성",
    "common.search": "검색",
    "common.filter": "필터",
    "common.all": "전체",
    "common.none": "없음",
    "common.loading": "불러오는 중...",
    "common.error": "오류가 발생했습니다.",
    "common.networkError": "네트워크 오류가 발생했습니다.",
    "common.retry": "다시 시도",
    "common.confirm": "확인",
    "common.close": "닫기",
    "common.yes": "예",
    "common.no": "아니오",

    // Errors
    "error.validation": "입력값을 확인해 주세요.",
    "error.notFound": "요청한 리소스를 찾을 수 없습니다.",
    "error.methodNotAllowed": "허용되지 않은 요청입니다.",
    "error.conflict": "데이터 충돌이 발생했습니다.",
    "error.internal": "서버 오류가 발생했습니다.",
    "error.generic": "오류가 발생했습니다.",
  },
  ja: {
    // App
    "app.title": "マイウェブ",

    // Navigation
    "nav.dashboard": "ダッシュボード",
    "nav.calendar": "カレンダー",
    "nav.todos": "タスク",
    "nav.categories": "カテゴリ",

    // Dashboard
    "dashboard.title": "ダッシュボード",
    "dashboard.today": "今日",
    "dashboard.todayEvents": "今日の予定",
    "dashboard.pendingTodos": "未完了タスク",
    "dashboard.priorityCounts": "優先度内訳",
    "dashboard.noEvents": "今日の予定はありません。",
    "dashboard.noTodos": "未完了タスクはありません。",

    // Calendar
    "calendar.title": "カレンダー",
    "calendar.today": "今日",
    "calendar.prevMonth": "前の月",
    "calendar.nextMonth": "次の月",
    "calendar.allDay": "終日",
    "calendar.noEvents": "予定はありません。",
    "calendar.searchPlaceholder": "予定のタイトル・メモを検索...",
    "calendar.filterReset": "リセット",

    // Todo
    "todo.title": "タスク",
    "todo.new": "新しいタスク",
    "todo.edit": "タスク編集",
    "todo.titleLabel": "タイトル",
    "todo.category": "カテゴリ",
    "todo.priority": "優先度",
    "todo.dueDate": "期限",
    "todo.done": "完了",
    "todo.notDone": "未完了",
    "todo.all": "すべて",
    "todo.search": "検索",
    "todo.searchPlaceholder": "タスクを検索...",
    "todo.filter": "フィルター",
    "todo.filterCategory": "カテゴリ",
    "todo.filterPriority": "優先度",
    "todo.filterDone": "状態",
    "todo.filterDueFrom": "期限開始",
    "todo.filterDueTo": "期限終了",
    "todo.noResults": "結果がありません。",
    "todo.deleteConfirm": "このタスクを削除しますか？",
    "todo.deleteConfirmTitle": "タスク削除",
    "todo.delete": "削除",
    "todo.cancel": "キャンセル",
    "todo.save": "保存",
    "todo.create": "作成",
    "todo.update": "更新",
    "todo.markDone": "完了にする",
    "todo.markNotDone": "未完了にする",

    // Category
    "category.title": "カテゴリ",
    "category.new": "新しいカテゴリ",
    "category.edit": "カテゴリ編集",
    "category.name": "名前",
    "category.namePlaceholder": "カテゴリ名",
    "category.noCategories": "カテゴリがありません。",
    "category.deleteConfirm": "このカテゴリを削除しますか？",
    "category.deleteConfirmTitle": "カテゴリ削除",
    "category.delete": "削除",
    "category.cancel": "キャンセル",
    "category.save": "保存",
    "category.create": "作成",
    "category.update": "更新",

    // Event
    "event.title": "予定",
    "event.new": "新しい予定",
    "event.edit": "予定編集",
    "event.titleLabel": "タイトル",
    "event.category": "カテゴリ",
    "event.priority": "優先度",
    "event.notes": "メモ",
    "event.allDay": "終日",
    "event.startDate": "開始",
    "event.endDate": "終了",
    "event.noEvents": "予定がありません。",
    "event.deleteConfirm": "この予定を削除しますか？",
    "event.deleteConfirmTitle": "予定削除",
    "event.delete": "削除",
    "event.cancel": "キャンセル",
    "event.save": "保存",
    "event.create": "作成",
    "event.update": "更新",

    // Priority
    "priority.high": "高",
    "priority.medium": "中",
    "priority.low": "低",

    // Common
    "common.save": "保存",
    "common.cancel": "キャンセル",
    "common.delete": "削除",
    "common.edit": "編集",
    "common.create": "作成",
    "common.search": "検索",
    "common.filter": "フィルター",
    "common.all": "すべて",
    "common.none": "なし",
    "common.loading": "読み込み中...",
    "common.error": "エラーが発生しました。",
    "common.networkError": "ネットワークエラーが発生しました。",
    "common.retry": "再試行",
    "common.confirm": "確認",
    "common.close": "閉じる",
    "common.yes": "はい",
    "common.no": "いいえ",

    // Errors
    "error.validation": "入力内容を確認してください。",
    "error.notFound": "リソースが見つかりません。",
    "error.methodNotAllowed": "許可されていないリクエストです。",
    "error.conflict": "データ競合が発生しました。",
    "error.internal": "サーバーエラーが発生しました。",
    "error.generic": "エラーが発生しました。",
  },
} as const;

// ─── Type-safe key ───────────────────────────────────────────────────────────

export type TranslationKey = keyof typeof translations.ko;

// ─── Language persistence ────────────────────────────────────────────────────

const STORAGE_KEY = "app.language";

export function getStoredLanguage(): AppLanguage {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "ko" || stored === "ja") return stored;
  } catch {
    /* localStorage unavailable */
  }
  return "ko";
}

export function setStoredLanguage(lang: AppLanguage): void {
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* localStorage unavailable */
  }
}

// ─── Translation ─────────────────────────────────────────────────────────────

export function t(key: TranslationKey, lang: AppLanguage = getStoredLanguage()): string {
  return translations[lang][key];
}

// ─── Priority label ──────────────────────────────────────────────────────────

export function priorityLabel(priority: Priority, lang: AppLanguage = getStoredLanguage()): string {
  return t(`priority.${priority}` as TranslationKey, lang);
}
