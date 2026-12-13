import { msg } from '@/locales/messageHelpers'
import type { UiMessageMap } from '@/locales/types'

export const fittingRoomUiMessages: UiMessageMap = {
  'ffxiv.tool.fittingRoom.title': msg({
    zh: '试衣间',
    en: 'Fitting Room',
    ja: '試着室',
    ko: '피팅룸'
  }),
  'ffxiv.tool.fittingRoom.summary': msg({
    zh: '3D 试穿装备',
    en: '3D gear preview',
    ja: '装備の3D試着',
    ko: '장비 3D 착용'
  }),
  'ffxiv.fittingRoom.presets': msg({
    zh: '试穿预设',
    en: 'Preview presets',
    ja: '試着プリセット',
    ko: '착용 프리셋'
  }),
  'ffxiv.fittingRoom.preset.shirt': msg({
    zh: '咏诗衬衫',
    en: 'Poet shirt',
    ja: '詠詩のシャツ',
    ko: '시인의 셔츠'
  }),
  'ffxiv.fittingRoom.preset.outfit': msg({
    zh: '咏诗套装',
    en: 'Poet set',
    ja: '詠詩のセット',
    ko: '시인의 세트'
  }),
  'ffxiv.fittingRoom.frameTitle': msg({
    zh: '3D 试穿预览',
    en: '3D fitting preview',
    ja: '3D試着プレビュー',
    ko: '3D 착용 미리보기'
  }),
  'ffxiv.fittingRoom.loading': msg({
    zh: '正在加载 3D 模型…',
    en: 'Loading 3D model…',
    ja: '3Dモデルを読み込み中…',
    ko: '3D 모델 불러오는 중…'
  }),
  'ffxiv.fittingRoom.hint': msg({
    zh: '拖动旋转 · 滚轮或双指缩放 · 右键拖动平移',
    en: 'Drag to rotate · scroll or pinch to zoom · right-drag to pan',
    ja: 'ドラッグで回転 · スクロールまたはピンチで拡大 · 右ドラッグで移動',
    ko: '드래그로 회전 · 스크롤 또는 핀치로 확대 · 오른쪽 드래그로 이동'
  }),
  'ffxiv.fittingRoom.note': msg({
    zh: '当前为静态预烘焙预览，暂不支持选装、染色与种族切换。',
    en: 'Static pre-baked preview. Gear swapping, dyeing, and race switching are not supported yet.',
    ja: '現在は静的プリベイクプレビューです。装備変更・染色・種族変更には未対応です。',
    ko: '현재는 정적 사전 렌더링 미리보기이며, 장비 변경·염색·종족 변경은 지원하지 않습니다.'
  })
}
