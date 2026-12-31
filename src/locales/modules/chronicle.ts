import type { UiMessageMap } from '@/locales/types'
import { msg, same } from '@/locales/messageHelpers'

export const chronicleUiMessages: UiMessageMap = {
  'chronicle.title': msg({
    zh: '幻想',
    en: 'Fantasia',
    ja: '幻想',
    ko: '환상'
  }),
  'chronicle.backDesktop': msg({
    zh: '桌面',
    en: 'Desktop',
    ja: 'デスクトップ',
    ko: '바탕화면'
  }),
  'chronicle.upLevel': msg({
    zh: '上级',
    en: 'Up',
    ja: '上位へ',
    ko: '상위'
  }),
  'chronicle.openIndex': msg({
    zh: '索引',
    en: 'Index',
    ja: '索引',
    ko: '색인'
  }),
  'chronicle.viewArtwork': msg({
    zh: '插画',
    en: 'Artwork',
    ja: 'アート',
    ko: '일러스트'
  }),
  'chronicle.closePanel': msg({
    zh: '收起',
    en: 'Close',
    ja: '閉じる',
    ko: '닫기'
  }),
  'chronicle.toggleMenu': msg({
    zh: '展开详情',
    en: 'Details',
    ja: '詳細',
    ko: '상세'
  }),
  'chronicle.sectionSubregions': msg({
    zh: '下辖地区',
    en: 'Subregions',
    ja: '下位地域',
    ko: '하위 지역'
  }),
  'chronicle.sectionGeography': msg({
    zh: '地理',
    en: 'Geography',
    ja: '地理',
    ko: '지리'
  }),
  'chronicle.sectionClimate': msg({
    zh: '气候',
    en: 'Climate',
    ja: '気候',
    ko: '기후'
  }),
  'chronicle.sectionPeoples': msg({
    zh: '人种',
    en: 'Peoples',
    ja: '人種 | 部族',
    ko: '인종 | 부족'
  }),
  'chronicle.sectionAlliedSocieties': msg({
    zh: '友好部族',
    en: 'Allied Societies',
    ja: '友好部族',
    ko: '우호 부족'
  }),
  'chronicle.sectionPolities': msg({
    zh: '信仰与建制',
    en: 'Faiths & Polities',
    ja: '信仰 | 体制',
    ko: '신앙 | 체제'
  }),
  'chronicle.sectionWeather': msg({
    zh: '气候天象',
    en: 'Weather',
    ja: '天候',
    ko: '기후'
  }),
  'chronicle.sectionBgm': msg({
    zh: '风土曲目',
    en: 'Themes',
    ja: '楽曲',
    ko: '악곡'
  }),
  'chronicle.sectionQuests': msg({
    zh: '相关任务',
    en: 'Related Quests',
    ja: '関連クエスト',
    ko: '관련 퀘스트'
  }),
  'chronicle.filterCodex': msg({
    zh: '见闻手记',
    en: 'Chronicles',
    ja: '見聞録',
    ko: '견문록'
  }),
  'chronicle.filterSightseeing': msg({
    zh: '探索笔记',
    en: 'Sightseeing',
    ja: '探検手帳',
    ko: '탐험수첩'
  }),
  'chronicle.filterProduce': msg({
    zh: '风土物产',
    en: 'Specialties',
    ja: '特産 | 食文化',
    ko: '특산물'
  }),
  'chronicle.filterFish': msg({
    zh: '水系与鱼拓',
    en: 'Waters & Fish',
    ja: '水系 | 魚拓',
    ko: '수계 | 어류'
  }),
  'chronicle.filterFolk': msg({
    zh: '理符委托',
    en: 'Guildleves',
    ja: 'ギルドリーヴ',
    ko: '길드 의뢰'
  }),
  'chronicle.filterFate': msg({
    zh: '临危受命',
    en: 'F.A.T.E.',
    ja: 'F.A.T.E.',
    ko: '돌발 임무'
  }),
  'chronicle.filterBestiary': msg({
    zh: '生灵与魔物传闻',
    en: 'Fauna & Hunt Lore',
    ja: '生態 | モブ伝承',
    ko: '생태 | 마물 전승'
  }),
  'chronicle.tabPlaces': msg({
    zh: '地域',
    en: 'Places',
    ja: '地域',
    ko: '지역'
  }),
  'chronicle.tabPeoples': msg({
    zh: '人种',
    en: 'Peoples',
    ja: '人種',
    ko: '인종'
  }),
  'chronicle.tabAlliedSocieties': msg({
    zh: '友好部族',
    en: 'Allied Societies',
    ja: '友好部族',
    ko: '우호 부족'
  }),
  'chronicle.tabQuests': msg({
    zh: '任务',
    en: 'Quests',
    ja: 'クエスト',
    ko: '퀘스트'
  }),
  'chronicle.tabChronology': msg({
    zh: '纪年',
    en: 'Chronology',
    ja: '年表',
    ko: '연표'
  }),
  'chronicle.eraAll': msg({
    zh: '全部',
    en: 'All',
    ja: 'すべて',
    ko: '전체'
  }),
  'chronicle.eraAncient': msg({
    zh: '创世～第五星历',
    en: '1st–5th Eras',
    ja: '創世～第五星暦',
    ko: '창세~제5성력'
  }),
  'chronicle.eraSixth': msg({
    zh: '第六星历',
    en: '6th Astral Era',
    ja: '第六星暦',
    ko: '제6성력'
  }),
  'chronicle.eraSeventh': msg({
    zh: '第七星历',
    en: '7th Astral Era',
    ja: '第七星暦',
    ko: '제7성력'
  }),
  'chronicle.eraFirstWorld': msg({
    zh: '第一世界',
    en: 'The First',
    ja: '第一世界',
    ko: '제1세계'
  }),
  'chronicle.searchPlaceholder': msg({
    zh: '检索地区、人种、任务…',
    en: 'Search places, peoples, quests…',
    ja: '地域、人種、クエストを検索…',
    ko: '지역, 인종, 퀘스트 검색…'
  }),
  'chronicle.locateOnMap': msg({
    zh: '定位',
    en: 'Locate',
    ja: '位置',
    ko: '위치'
  }),
  'chronicle.zoomIn': msg({
    zh: '放大',
    en: 'Zoom in',
    ja: '拡大',
    ko: '확대'
  }),
  'chronicle.zoomOut': msg({
    zh: '缩小',
    en: 'Zoom out',
    ja: '縮小',
    ko: '축소'
  }),
  'chronicle.resetView': msg({
    zh: '复位',
    en: 'Reset',
    ja: 'リセット',
    ko: '초기화'
  }),
  'chronicle.togglePins': msg({
    zh: '显隐地名',
    en: 'Toggle labels',
    ja: '地名表示切替',
    ko: '지명 표시 전환'
  }),
  'chronicle.levelPrefix': msg({
    zh: 'Lv.{level}',
    en: 'Lv. {level}',
    ja: 'Lv.{level}',
    ko: 'Lv.{level}'
  }),
  'chronicle.placeCountUnit': msg({
    zh: '{count} 处',
    en: '{count} places',
    ja: '{count} 箇所',
    ko: '{count}곳'
  }),
  'chronicle.noMatches': msg({
    zh: '无匹配条目',
    en: 'No matches',
    ja: '該当なし',
    ko: '일치 항목 없음'
  }),
  'chronicle.pendingNote': same('占位用，待编辑'),
  'chronicle.mapLoadFailed': msg({
    zh: '本地海图资源未生成（请运行 scripts/chronicle/extract-local-assets.py）',
    en: 'Local map assets unavailable (run scripts/chronicle/extract-local-assets.py)',
    ja: 'ローカル地図未生成（scripts/chronicle/extract-local-assets.py を実行）',
    ko: '로컬 지도 미생성 (scripts/chronicle/extract-local-assets.py 실행)'
  }),
  'chronicle.localeMenuAria': msg({
    zh: '切换语言',
    en: 'Language',
    ja: '言語',
    ko: '언어'
  })
}
