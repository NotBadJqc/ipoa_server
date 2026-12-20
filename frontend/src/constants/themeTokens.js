/**
 * 全站配色令牌清单（管理后台「配色方案」使用）
 * 每个令牌对应 global.css 中的一个 CSS 变量，浅色 / 深色分别可调。
 * type: 'color' 为纯色（支持取色器），'alpha' 为含透明度颜色（文本输入 rgb/rgba）。
 * desc: 令牌含义（实际影响范围），显示在配色方案页面每一行的标签下方。
 */
export const THEME_GROUPS = [
  {
    key: 'brand', name: '品牌色', desc: '主题色及其衍生状态色',
    tokens: [
      { k: 'accent', label: '主题色', desc: '链接、选中态、徽章、强调元素的主色' },
      { k: 'accent-hover', label: '主题色 · 悬停', desc: '主题色元素的鼠标悬停态（如首页主按钮）' },
      { k: 'accent-subtle', label: '主题色 · 浅底', desc: '选中项胶囊底色、徽章底、浅色强调背景' },
    ],
  },
  {
    key: 'primary-ramp', name: '主色色阶', desc: '组件库 primary 调色板（按钮、链接、进度等）',
    tokens: [
      { k: 'ui-primary', label: 'primary（默认）', desc: 'Nuxt UI 组件默认主色（primary）' },
      { k: 'ui-color-primary-50', label: 'primary-50', desc: '色阶 50：最浅，浅色底、悬浮背景' },
      { k: 'ui-color-primary-100', label: 'primary-100', desc: '色阶 100：浅底、次级强调背景' },
      { k: 'ui-color-primary-200', label: 'primary-200', desc: '色阶 200：浅色描边、分割' },
      { k: 'ui-color-primary-300', label: 'primary-300', desc: '色阶 300：中浅，hover 衍生色' },
      { k: 'ui-color-primary-400', label: 'primary-400', desc: '色阶 400：中浅主色、图标' },
      { k: 'ui-color-primary-500', label: 'primary-500', desc: '色阶 500：标准主色（按钮 / 开关 / 进度条）' },
      { k: 'ui-color-primary-600', label: 'primary-600', desc: '色阶 600：hover / active 加深' },
      { k: 'ui-color-primary-700', label: 'primary-700', desc: '色阶 700：深色描边、active 态' },
      { k: 'ui-color-primary-800', label: 'primary-800', desc: '色阶 800：深底背景' },
      { k: 'ui-color-primary-900', label: 'primary-900', desc: '色阶 900：更深底色（深色模式浅层）' },
      { k: 'ui-color-primary-950', label: 'primary-950', desc: '色阶 950：最深，深色模式容器底' },
    ],
  },
  {
    key: 'surface', name: '背景与容器', desc: '页面背景、大容器、小容器、浮层、侧边栏',
    tokens: [
      { k: 'canvas', label: '页面背景', desc: '全局页面底色 + 大容器（浅 f5fbf7 / 深 0e1513）' },
      { k: 'canvas-inset', label: '小容器', desc: '内嵌小容器：表单区块、代码块、卡片内分区' },
      { k: 'canvas-subtle', label: '小容器 · 次', desc: '更弱的内嵌底：表格行悬停、次要面板、骨架屏' },
      { k: 'canvas-overlay', label: '大容器 / 浮层', desc: '卡片、弹窗、下拉菜单等浮起容器的底色' },
      { k: 'sidebar-bg', label: '侧边栏', desc: '账户区 / 仪表盘左侧边栏背景' },
      { k: 'glass-bg', label: '毛玻璃导航', desc: '顶部毛玻璃条、浮动胶囊底色（半透明）', type: 'alpha' },
    ],
  },
  {
    key: 'text', name: '文字', desc: '正文、次要、弱化、反色文字',
    tokens: [
      { k: 'fg-default', label: '正文', desc: '全局正文、标题文字' },
      { k: 'fg-muted', label: '次要文字', desc: '说明、副标题、辅助信息' },
      { k: 'fg-subtle', label: '弱化文字', desc: '占位符、标签、页脚、时间戳、弱图标' },
      { k: 'fg-onemph', label: '强调前景', desc: '强调前景色（当前预留，未被直接引用）' },
    ],
  },
  {
    key: 'border', name: '描边', desc: '容器描边与组件描边',
    tokens: [
      { k: 'border-default', label: '容器描边', desc: '卡片、分组、输入组件的外框线' },
      { k: 'border-muted', label: '容器描边 · 次', desc: '更浅的分隔线、次要边框、毛玻璃边' },
      { k: 'border-control', label: '组件描边', desc: '输入框、取色器、描边按钮的边线' },
    ],
  },
  {
    key: 'button', name: '按钮', desc: '主要 / 次要 / 描边按钮三档',
    tokens: [
      { k: 'btn-primary-bg', label: '主要按钮 · 背景', desc: '主要按钮（btn-primary）背景' },
      { k: 'btn-primary-bg-hover', label: '主要按钮 · 悬停', desc: '主要按钮鼠标悬停背景' },
      { k: 'btn-primary-fg', label: '主要按钮 · 文字', desc: '主要按钮上的文字 / 图标颜色' },
      { k: 'btn-secondary-bg', label: '次要按钮 · 背景', desc: '次要按钮（btn-secondary）背景' },
      { k: 'btn-secondary-fg', label: '次要按钮 · 文字', desc: '次要按钮上的文字 / 图标颜色' },
      { k: 'btn-outline-border', label: '描边按钮 · 描边', desc: '描边按钮（.btn 默认款）边线颜色' },
      { k: 'btn-outline-fg', label: '描边按钮 · 文字', desc: '描边按钮上的文字 / 图标颜色' },
    ],
  },
  {
    key: 'state', name: '功能色', desc: '成功、危险、警告、提示',
    tokens: [
      { k: 'success', label: '成功', desc: '通过徽章、成功提示、绿色状态点' },
      { k: 'danger', label: '危险', desc: '驳回徽章、删除/封禁按钮、错误提示' },
      { k: 'warn', label: '警告', desc: '待审核徽章文字、警示文字' },
      { k: 'warn-bg', label: '警告 · 底色', desc: '警告徽章 / 提示条的背景色' },
      { k: 'info', label: '提示', desc: '信息提示、toast info 图标色' },
    ],
  },
  {
    key: 'field', name: '表单控件', desc: '输入框、文本域、下拉框',
    tokens: [
      { k: 'md3-field-bg', label: '输入框背景', desc: '输入框 / 文本域 / 下拉框默认背景' },
      { k: 'md3-field-bg-hover', label: '输入框 · 悬停', desc: '输入框鼠标悬停背景' },
      { k: 'md3-field-bg-focus', label: '输入框 · 聚焦', desc: '输入框获得焦点背景' },
      { k: 'md3-state-hover', label: '交互遮罩 · 悬停', desc: '按钮 / 行悬停时的半透明叠加色', type: 'alpha' },
      { k: 'md3-state-press', label: '交互遮罩 · 按下', desc: '按钮 / 行按下时的半透明叠加色', type: 'alpha' },
    ],
  },
  {
    key: 'nuxtui', name: '组件库语义色', desc: 'Nuxt UI 的 bg / border / text 语义令牌',
    tokens: [
      { k: 'ui-bg', label: 'bg · 默认', desc: 'Nuxt UI 页面底色（bg-default，深色为页面黑）' },
      { k: 'ui-bg-muted', label: 'bg · muted', desc: 'bg-muted 工具类：次级背景区块' },
      { k: 'ui-bg-elevated', label: 'bg · elevated', desc: 'bg-elevated：侧边栏、弹窗等浮起层背景' },
      { k: 'ui-bg-accented', label: 'bg · accented', desc: 'bg-accented：悬停高亮、强调底色块' },
      { k: 'ui-bg-inverted', label: 'bg · inverted', desc: 'bg-inverted：反色区块背景' },
      { k: 'ui-border', label: 'border · 默认', desc: 'border-default 工具类：组件外框' },
      { k: 'ui-border-muted', label: 'border · muted', desc: 'border-muted：更浅的分隔线' },
      { k: 'ui-border-accented', label: 'border · accented', desc: 'border-accented：强调 / 悬停边线' },
      { k: 'ui-border-inverted', label: 'border · inverted', desc: 'border-inverted：反色边线' },
      { k: 'ui-text', label: 'text · 默认', desc: 'text-default：组件默认文字' },
      { k: 'ui-text-muted', label: 'text · muted', desc: 'text-muted：次要说明文字' },
      { k: 'ui-text-dimmed', label: 'text · dimmed', desc: 'text-dimmed：图标、时间戳等最弱文字' },
      { k: 'ui-text-toned', label: 'text · toned', desc: 'text-toned：柔和色调的正文' },
      { k: 'ui-text-highlighted', label: 'text · highlighted', desc: 'text-highlighted：标题、强调文字' },
      { k: 'ui-text-inverted', label: 'text · inverted', desc: 'text-inverted：反色背景上的文字' },
    ],
  },
]

export const TOKEN_KEYS = THEME_GROUPS.flatMap((g) => g.tokens.map((t) => t.k))

const L = {
  accent: '#076b5b', 'accent-hover': '#05574a', 'accent-subtle': '#d9ece6',
  'ui-primary': '#076b5b',
  'ui-color-primary-50': '#eaf7f3', 'ui-color-primary-100': '#d3efe8',
  'ui-color-primary-200': '#a9dfd3', 'ui-color-primary-300': '#7ccdbd',
  'ui-color-primary-400': '#43b09c', 'ui-color-primary-500': '#076b5b',
  'ui-color-primary-600': '#05594c', 'ui-color-primary-700': '#04483e',
  'ui-color-primary-800': '#033830', 'ui-color-primary-900': '#022a24',
  'ui-color-primary-950': '#011a16',
  canvas: '#f5fbf7', 'canvas-inset': '#e9efec', 'canvas-subtle': '#e9efec',
  'canvas-overlay': '#f5fbf7', 'sidebar-bg': '#d5dbd8',
  'glass-bg': 'rgba(245, 251, 247, 0.72)',
  'fg-default': '#12231e', 'fg-muted': '#4f625c', 'fg-subtle': '#6f7976', 'fg-onemph': '#ffffff',
  'border-default': '#bfc9c4', 'border-muted': '#cfd7d3', 'border-control': '#6f7976',
  'btn-primary-bg': '#076b5b', 'btn-primary-bg-hover': '#05574a', 'btn-primary-fg': '#ffffff',
  'btn-secondary-bg': '#cde8df', 'btn-secondary-fg': '#334b45',
  'btn-outline-border': '#6f7976', 'btn-outline-fg': '#076b5b',
  success: '#1a7f37', danger: '#cf222e', warn: '#9a6700', 'warn-bg': '#fff8c5', info: '#076b5b',
  'md3-field-bg': '#e9efec', 'md3-field-bg-hover': '#e1e9e5', 'md3-field-bg-focus': '#f5fbf7',
  'md3-state-hover': 'rgba(7, 107, 91, 0.08)', 'md3-state-press': 'rgba(7, 107, 91, 0.12)',
  'ui-bg': '#f5fbf7', 'ui-bg-muted': '#e9efec', 'ui-bg-elevated': '#f5fbf7',
  'ui-bg-accented': '#e9efec', 'ui-bg-inverted': '#12231e',
  'ui-border': '#bfc9c4', 'ui-border-muted': '#bfc9c4', 'ui-border-accented': '#6f7976',
  'ui-border-inverted': '#12231e',
  'ui-text': '#12231e', 'ui-text-muted': '#4f625c', 'ui-text-dimmed': '#6f7976',
  'ui-text-toned': '#33463f', 'ui-text-highlighted': '#08120f', 'ui-text-inverted': '#ffffff',
}

const D = {
  accent: '#84d6c2', 'accent-hover': '#9fe4d3', 'accent-subtle': '#334b45',
  'ui-primary': '#84d6c2',
  'ui-color-primary-50': '#0b211c', 'ui-color-primary-100': '#113029',
  'ui-color-primary-200': '#17453b', 'ui-color-primary-300': '#215d50',
  'ui-color-primary-400': '#3fa08c', 'ui-color-primary-500': '#84d6c2',
  'ui-color-primary-600': '#9ae0cf', 'ui-color-primary-700': '#b0e9dc',
  'ui-color-primary-800': '#c7f1e7', 'ui-color-primary-900': '#ddf8f1',
  'ui-color-primary-950': '#effcf8',
  canvas: '#0e1513', 'canvas-inset': '#1b211f', 'canvas-subtle': '#1b211f',
  'canvas-overlay': '#343b38', 'sidebar-bg': '#0e1513',
  'glass-bg': 'rgba(14, 21, 19, 0.72)',
  'fg-default': '#e4efeb', 'fg-muted': '#a2b3ad', 'fg-subtle': '#89938f', 'fg-onemph': '#00382e',
  'border-default': '#2a3330', 'border-muted': '#202925', 'border-control': '#55605b',
  'btn-primary-bg': '#84d6c2', 'btn-primary-bg-hover': '#9fe4d3', 'btn-primary-fg': '#00382e',
  'btn-secondary-bg': '#334b45', 'btn-secondary-fg': '#cde8df',
  'btn-outline-border': '#55605b', 'btn-outline-fg': '#84d6c2',
  success: '#3fb950', danger: '#f85149', warn: '#d29922', 'warn-bg': '#272115', info: '#84d6c2',
  'md3-field-bg': '#1b211f', 'md3-field-bg-hover': '#222b28', 'md3-field-bg-focus': '#0e1513',
  'md3-state-hover': 'rgba(132, 214, 194, 0.10)', 'md3-state-press': 'rgba(132, 214, 194, 0.16)',
  'ui-bg': '#0e1513', 'ui-bg-muted': '#1b211f', 'ui-bg-elevated': '#343b38',
  'ui-bg-accented': '#3f4946', 'ui-bg-inverted': '#e4efeb',
  'ui-border': '#2a3330', 'ui-border-muted': '#2a3330', 'ui-border-accented': '#55605b',
  'ui-border-inverted': '#e4efeb',
  'ui-text': '#e4efeb', 'ui-text-muted': '#a2b3ad', 'ui-text-dimmed': '#89938f',
  'ui-text-toned': '#c3d2cc', 'ui-text-highlighted': '#ffffff', 'ui-text-inverted': '#00382e',
}

export const DEFAULT_THEME = { light: L, dark: D }
