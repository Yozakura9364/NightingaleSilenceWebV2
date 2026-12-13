import { msg } from '@/locales/messageHelpers'
import type { UiMessageMap } from '@/locales/types'

export const furnitureUiMessages: UiMessageMap = {
  'furniture.title': msg({ zh: '家具', en: 'Furniture', ja: '家具', ko: '가구' }),
  'furniture.searchLabel': msg({ zh: '搜索', en: 'Search', ja: '検索', ko: '검색' }),
  'furniture.searchPlaceholder': msg({
    zh: '搜索名称或物品 ID',
    en: 'Search names or item ID',
    ja: '名前またはアイテムIDで検索',
    ko: '이름 또는 아이템 ID 검색'
  }),
  'furniture.filters': msg({ zh: '筛选', en: 'Filters', ja: '絞り込み', ko: '필터' }),
  // 移动端的筛选按钮：筛选面板收在抽屉里，把结果数并进按钮，关着抽屉也能看到。
  'furniture.filtersWithCount': msg({
    zh: '筛选 · {count} 件',
    en: 'Filters · {count}',
    ja: '絞り込み · {count} 件',
    ko: '필터 · {count}개'
  }),
  'furniture.openFilters': msg({
    zh: '打开筛选',
    en: 'Open filters',
    ja: '絞り込みを開く',
    ko: '필터 열기'
  }),
  'furniture.closeFilters': msg({
    zh: '关闭筛选',
    en: 'Close filters',
    ja: '絞り込みを閉じる',
    ko: '필터 닫기'
  }),
  'furniture.resetFilters': msg({
    zh: '重置筛选',
    en: 'Reset filters',
    ja: '絞り込みをリセット',
    ko: '필터 초기화'
  }),
  'furniture.closeDetail': msg({
    zh: '关闭详情',
    en: 'Close details',
    ja: '詳細を閉じる',
    ko: '상세 정보 닫기'
  }),
  'furniture.previousItem': msg({
    zh: '上一件家具',
    en: 'Previous furniture',
    ja: '前の家具',
    ko: '이전 가구'
  }),
  'furniture.nextItem': msg({
    zh: '下一件家具',
    en: 'Next furniture',
    ja: '次の家具',
    ko: '다음 가구'
  }),
  'furniture.categoryLabel': msg({ zh: '主分类', en: 'Category', ja: '分類', ko: '분류' }),
  'furniture.categoryAll': msg({ zh: '全部', en: 'All', ja: 'すべて', ko: '전체' }),
  'furniture.categoryFurniture': msg({
    zh: '室内家具',
    en: 'Indoor furniture',
    ja: '調度品',
    ko: '실내 가구'
  }),
  'furniture.categoryYard': msg({
    zh: '庭具',
    en: 'Outdoor furnishings',
    ja: '庭具',
    ko: '정원 가구'
  }),
  'furniture.categoryInterior': msg({
    zh: '内装',
    en: 'Interior fixtures',
    ja: '内装建材',
    ko: '내부 자재'
  }),
  'furniture.categoryExterior': msg({
    zh: '外装',
    en: 'Exterior fixtures',
    ja: '外装建材',
    ko: '외부 자재'
  }),
  'furniture.uiCategoryLabel': msg({
    zh: '物品分类',
    en: 'Item category',
    ja: 'アイテム分類',
    ko: '아이템 분류'
  }),
  'furniture.sourceLabel': msg({
    zh: '获取来源',
    en: 'Acquisition',
    ja: '入手方法',
    ko: '획득 방법'
  }),
  'furniture.sourceAll': msg({
    zh: '全部来源',
    en: 'All sources',
    ja: 'すべての入手方法',
    ko: '모든 획득 방법'
  }),
  'furniture.sourceCraft': msg({ zh: '制作', en: 'Crafting', ja: '制作', ko: '제작' }),
  'furniture.sourceGilShop': msg({
    zh: '金币商店',
    en: 'Gil shop',
    ja: 'ギルショップ',
    ko: '길 상점'
  }),
  'furniture.sourceSpecialShop': msg({
    zh: '特殊兑换',
    en: 'Special shop',
    ja: '特殊ショップ',
    ko: '특수 상점'
  }),
  'furniture.sourceQuest': msg({
    zh: '任务奖励',
    en: 'Quest reward',
    ja: 'クエスト報酬',
    ko: '퀘스트 보상'
  }),
  'furniture.sourceStore': msg({
    zh: '国服商城',
    en: 'CN Online Store',
    ja: '中国版オンラインストア',
    ko: '중국 온라인 스토어'
  }),
  'furniture.storeAvailable': msg({ zh: '在售', en: 'Available', ja: '販売中', ko: '판매 중' }),
  'furniture.storeItem': msg({ zh: '单品', en: 'Single item', ja: '単品', ko: '단품' }),
  'furniture.storePack': msg({ zh: '多件装', en: 'Multipack', ja: 'まとめ売り', ko: '묶음' }),
  'furniture.storeSet': msg({ zh: '套装', en: 'Set', ja: 'セット', ko: '세트' }),
  'furniture.storeLink': msg({
    zh: '前往商城',
    en: 'View in store',
    ja: 'ストアで見る',
    ko: '스토어에서 보기'
  }),
  'furniture.currencyPoints': msg({ zh: '点券', en: 'points', ja: 'ポイント', ko: '포인트' }),
  'furniture.sourceManual': msg({
    zh: '其他已核实来源',
    en: 'Other verified source',
    ja: 'その他の確認済み入手方法',
    ko: '기타 확인된 획득 방법'
  }),
  'furniture.patchLabel': msg({ zh: '版本', en: 'Patch', ja: 'パッチ', ko: '패치' }),
  'furniture.patchAll': msg({
    zh: '全部版本',
    en: 'All patches',
    ja: 'すべてのパッチ',
    ko: '모든 패치'
  }),
  'furniture.patchUnknown': msg({
    zh: '版本待核实',
    en: 'Patch unverified',
    ja: 'パッチ未確認',
    ko: '패치 미확인'
  }),
  'furniture.dataPatch': msg({
    zh: '数据版本',
    en: 'Data patch',
    ja: 'データパッチ',
    ko: '데이터 패치'
  }),
  'furniture.releasePatch': msg({
    zh: '实装版本',
    en: 'Release patch',
    ja: '実装パッチ',
    ko: '구현 패치'
  }),
  'furniture.dyeLabel': msg({ zh: '染色', en: 'Dyeable', ja: '染色', ko: '염색' }),
  'furniture.marketLabel': msg({
    zh: '市场交易',
    en: 'Marketable',
    ja: 'マーケット取引',
    ko: '시장 거래'
  }),
  'furniture.filterAll': msg({ zh: '不限', en: 'All', ja: 'すべて', ko: '전체' }),
  'furniture.optionYes': msg({ zh: '是', en: 'Yes', ja: 'はい', ko: '예' }),
  'furniture.optionNo': msg({ zh: '否', en: 'No', ja: 'いいえ', ko: '아니요' }),
  'furniture.sortLabel': msg({ zh: '排序', en: 'Sort', ja: '並び順', ko: '정렬' }),
  'furniture.sortNewest': msg({
    zh: '新版本优先',
    en: 'Newest patch',
    ja: '新しいパッチ順',
    ko: '최신 패치순'
  }),
  'furniture.sortOldest': msg({
    zh: '旧版本优先',
    en: 'Oldest patch',
    ja: '古いパッチ順',
    ko: '오래된 패치순'
  }),
  'furniture.sortName': msg({ zh: '名称', en: 'Name', ja: '名前', ko: '이름' }),
  'furniture.sortId': msg({ zh: '物品 ID', en: 'Item ID', ja: 'アイテムID', ko: '아이템 ID' }),
  'furniture.loading': msg({
    zh: '加载中…',
    en: 'Loading…',
    ja: '読み込み中…',
    ko: '불러오는 중…'
  }),
  'furniture.loadError': msg({
    zh: '家具数据加载失败',
    en: 'Failed to load furniture data',
    ja: '家具データの読み込みに失敗しました',
    ko: '가구 데이터를 불러오지 못했습니다'
  }),
  'furniture.retry': msg({ zh: '重试', en: 'Retry', ja: '再試行', ko: '다시 시도' }),
  'furniture.emptyTitle': msg({
    zh: '没有符合当前条件的家具',
    en: 'No furniture matches these filters',
    ja: '条件に一致する家具がありません',
    ko: '조건에 맞는 가구가 없습니다'
  }),
  'furniture.resultUnit': msg({ zh: '件结果', en: 'results', ja: '件', ko: '개 결과' }),
  'furniture.loadMore': msg({
    zh: '加载更多',
    en: 'Load more',
    ja: 'さらに読み込む',
    ko: '더 불러오기'
  }),
  'furniture.itemId': msg({ zh: '物品 ID', en: 'Item ID', ja: 'アイテムID', ko: '아이템 ID' }),
  'furniture.rarity': msg({ zh: '稀有度', en: 'Rarity', ja: 'レアリティ', ko: '희귀도' }),
  'furniture.description': msg({ zh: '物品描述', en: 'Description', ja: '説明', ko: '설명' }),
  'furniture.noDescription': msg({
    zh: '暂无物品描述',
    en: 'No description available',
    ja: '説明はありません',
    ko: '설명이 없습니다'
  }),
  'furniture.acquisitionTitle': msg({
    zh: '获取来源',
    en: 'Acquisition',
    ja: '入手方法',
    ko: '획득 방법'
  }),
  'furniture.acquisitionUnknown': msg({
    zh: '暂无已确认的获取来源',
    en: 'No verified acquisition source available',
    ja: '確認済みの入手方法はありません',
    ko: '확인된 획득 방법이 없습니다'
  }),
  // 卡片悬停提示里「获取来源」一栏的简短说法。
  'furniture.sourceNone': msg({
    zh: '暂无已确认来源',
    en: 'No verified source',
    ja: '確認済みの入手方法なし',
    ko: '확인된 획득 방법 없음'
  }),
  'furniture.ingredients': msg({ zh: '制作材料', en: 'Ingredients', ja: '素材', ko: '재료' }),
  'furniture.costs': msg({
    zh: '兑换所需',
    en: 'Required items',
    ja: '交換に必要なアイテム',
    ko: '교환 필요 아이템'
  }),
  'furniture.price': msg({ zh: '价格', en: 'Price', ja: '価格', ko: '가격' }),
  'furniture.currencyGil': msg({ zh: '金币', en: 'Gil', ja: 'ギル', ko: '길' }),
  'furniture.recipeLevel': msg({
    zh: '配方等级',
    en: 'Recipe level',
    ja: 'レシピレベル',
    ko: '레시피 레벨'
  }),
  'furniture.classJob': msg({
    zh: '制作职业',
    en: 'Crafting class',
    ja: '制作クラス',
    ko: '제작 클래스'
  }),
  'furniture.rewardFixed': msg({
    zh: '固定奖励',
    en: 'Fixed reward',
    ja: '固定報酬',
    ko: '고정 보상'
  }),
  'furniture.rewardOptional': msg({
    zh: '可选奖励',
    en: 'Optional reward',
    ja: '選択報酬',
    ko: '선택 보상'
  }),
  'furniture.questLevel': msg({
    zh: '任务等级',
    en: 'Quest level',
    ja: 'クエストレベル',
    ko: '퀘스트 레벨'
  }),
  'furniture.location': msg({ zh: '地点', en: 'Location', ja: '場所', ko: '장소' }),
  'furniture.npc': msg({ zh: 'NPC', en: 'NPC', ja: 'NPC', ko: 'NPC' }),
  'furniture.coordinates': msg({ zh: '坐标', en: 'Coordinates', ja: '座標', ko: '좌표' }),
  'furniture.unlockAchievement': msg({
    zh: '解锁成就',
    en: 'Achievement unlock',
    ja: '解除条件のアチーブメント',
    ko: '해금 업적'
  }),
  'furniture.externalReferences': msg({
    zh: '外部参考',
    en: 'External references',
    ja: '外部参考',
    ko: '외부 참고 자료'
  }),
  'furniture.huijiWiki': msg({
    zh: '灰机 Wiki',
    en: 'Huiji Wiki',
    ja: 'Huiji Wiki',
    ko: 'Huiji Wiki'
  }),
  'furniture.lodestone': msg({
    zh: 'Lodestone',
    en: 'Lodestone',
    ja: 'Lodestone',
    ko: 'Lodestone'
  }),
  'furniture.garlandData': msg({
    zh: 'Garland Data',
    en: 'Garland Data',
    ja: 'Garland Data',
    ko: 'Garland Data'
  })
}
