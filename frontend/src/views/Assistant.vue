<template>
  <div class="assistant">
    <!-- 会话列表 -->
    <el-card class="sessions" body-style="padding: 10px">
      <el-button type="primary" style="width: 100%" @click="createSession">＋ 新会话</el-button>
      <div class="session-list">
        <div v-for="s in sessions" :key="s.id"
             class="session-item" :class="{ active: s.id === current?.id }"
             @click="switchSession(s)">
          <span class="session-title">{{ s.title }}</span>
          <el-icon class="del" @click.stop="removeSession(s)"><Delete /></el-icon>
        </div>
      </div>
    </el-card>

    <!-- 对话区 -->
    <el-card class="chat" body-style="padding: 0; height: 100%; display: flex; flex-direction: column">
      <div class="chat-head">
        <span>{{ current?.title || 'AI 运营助手' }}</span>
        <span class="chat-hint">可问：销量 / 库存 / 断货风险 / 公司 SOP，回答基于实时数据与知识库</span>
      </div>

      <div ref="scrollEl" class="messages">
        <div v-if="!current" class="empty">
          <el-empty description="新建会话开始对话，例如：上周哪个站点卖得最好？有什么断货风险？" />
        </div>
        <template v-else>
          <div v-for="(msg, i) in rendered" :key="i" class="msg" :class="msg.role">
            <div class="bubble">
              <!-- 工具调用过程 -->
              <div v-for="t in msg.tools" :key="t.call_id" class="tool-panel">
                <div class="tool-head" @click="t.open = !t.open">
                  <el-icon :color="t.ok === false ? '#f56c6c' : '#409eff'">
                    <Loading v-if="t.ok === undefined" /><CircleCheck v-else-if="t.ok" /><CircleClose v-else />
                  </el-icon>
                  <span class="tool-name">{{ t.name }}</span>
                  <code class="tool-args">{{ JSON.stringify(t.args) }}</code>
                  <el-icon class="fold"><ArrowDown :class="{ folded: !t.open }" /></el-icon>
                </div>
                <div v-show="t.open" class="tool-body">
                  <template v-if="t.result !== undefined">
                    <pre>{{ t.result }}</pre>
                  </template>
                  <span v-else class="tool-running">执行中…</span>
                </div>
              </div>
              <!-- 正文 -->
              <div v-if="msg.text" class="md" v-html="renderMd(msg.text)" />
              <span v-if="msg.streaming && !msg.text && !msg.tools.length" class="typing">思考中…</span>
              <span v-if="msg.streaming && msg.text" class="cursor">▍</span>
            </div>
          </div>
        </template>
      </div>

      <div class="input-bar">
        <el-input v-model="input" :disabled="streaming" placeholder="输入问题，Enter 发送"
                  @keyup.enter="send" size="large" clearable />
        <el-button type="primary" size="large" :loading="streaming" @click="send">发送</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { nextTick, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import MarkdownIt from 'markdown-it'
import http from '../api/http'
import { streamSSE } from '../api/sse'
import { useAuthStore } from '../stores/auth'

const md = new MarkdownIt({ breaks: true })
const renderMd = (t) => md.render(t || '')

const auth = useAuthStore()
const sessions = ref([])
const current = ref(null)
const rendered = ref([]) // [{role, text, tools:[{call_id,name,args,result,ok,open}], streaming}]
const input = ref('')
const streaming = ref(false)
const scrollEl = ref()

function scrollBottom() {
  nextTick(() => scrollEl.value?.scrollTo({ top: scrollEl.value.scrollHeight }))
}

/** 扁平历史消息 → 渲染回合（user 一项 / assistant 合并 tools + text） */
function buildRender(messages) {
  const out = []
  for (const m of messages) {
    if (m.role === 'user') {
      out.push({ role: 'user', text: m.content, tools: [] })
    } else if (m.role === 'assistant') {
      let last = out[out.length - 1]
      if (!last || last.role !== 'assistant') {
        last = { role: 'assistant', text: '', tools: [] }
        out.push(last)
      }
      if (m.content) last.text += m.content
      for (const tc of m.tool_calls || []) {
        last.tools.push({ call_id: tc.call_id, name: tc.name, args: safeJson(tc.arguments),
                          result: undefined, ok: undefined, open: false })
      }
    } else if (m.role === 'tool') {
      const last = out[out.length - 1]
      const slot = last?.tools.find((t) => t.call_id === m.tool_calls?.call_id)
      if (slot) {
        slot.result = m.content
        slot.ok = slot.result?.includes('"error"') ? false : true
      }
    }
  }
  return out
}

const safeJson = (s) => {
  try { return JSON.parse(s || '{}') } catch { return {} }
}

async function loadSessions() {
  const { data } = await http.get('/chat/sessions')
  sessions.value = data
  if (data.length && !current.value) await switchSession(data[0])
}

async function createSession() {
  const { data } = await http.post('/chat/sessions')
  sessions.value.unshift(data)
  await switchSession(data)
}

async function switchSession(s) {
  current.value = s
  const { data } = await http.get(`/chat/sessions/${s.id}/messages`)
  rendered.value = buildRender(data)
  scrollBottom()
}

async function removeSession(s) {
  await ElMessageBox.confirm(`删除会话「${s.title}」？`, '提示', { type: 'warning' })
  await http.delete(`/chat/sessions/${s.id}`)
  sessions.value = sessions.value.filter((x) => x.id !== s.id)
  if (current.value?.id === s.id) {
    current.value = null
    rendered.value = []
    if (sessions.value.length) await switchSession(sessions.value[0])
  }
}

async function send() {
  const content = input.value.trim()
  if (!content || streaming.value) return
  if (!current.value) await createSession()
  input.value = ''
  rendered.value.push({ role: 'user', text: content, tools: [] })
  const asst = { role: 'assistant', text: '', tools: [], streaming: true }
  rendered.value.push(asst)
  streaming.value = true
  scrollBottom()

  await streamSSE(`/api/chat/sessions/${current.value.id}/chat`, { content }, auth.token, (event, data) => {
    if (event === 'delta') {
      asst.text += data.text
      scrollBottom()
    } else if (event === 'tool_call') {
      asst.tools.push({ call_id: data.call_id, name: data.name, args: data.args,
                        result: undefined, ok: undefined, open: false })
      scrollBottom()
    } else if (event === 'tool_result') {
      const slot = asst.tools.find((t) => t.call_id === data.call_id)
      if (slot) { slot.result = data.summary; slot.ok = data.ok }
      scrollBottom()
    } else if (event === 'error') {
      asst.streaming = false
      streaming.value = false
      ElMessage.error(data.message)
    } else if (event === 'done') {
      if (data.title && current.value.title === '新会话') {
        current.value.title = data.title
        const row = sessions.value.find((x) => x.id === current.value.id)
        if (row) row.title = data.title
      }
    }
  })
  asst.streaming = false
  streaming.value = false
  scrollBottom()
}

onMounted(() => loadSessions())
</script>

<style scoped>
.assistant { display: flex; gap: 14px; height: calc(100vh - 130px); }
.sessions { width: 240px; flex-shrink: 0; overflow: auto; }
.session-list { margin-top: 10px; }
.session-item {
  display: flex; align-items: center; justify-content: space-between;
  padding: 9px 10px; border-radius: 7px; cursor: pointer; color: #435;
  font-size: 13px; margin-bottom: 2px;
}
.session-item:hover { background: #f0f4f8; }
.session-item.active { background: #e6f0ff; color: #1f6feb; font-weight: 600; }
.session-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.del { visibility: hidden; color: #98a6b3; }
.session-item:hover .del { visibility: visible; }
.chat { flex: 1; min-width: 0; }
.chat-head {
  padding: 12px 16px; border-bottom: 1px solid #ebeef5;
  font-weight: 600; display: flex; flex-direction: column; gap: 2px;
}
.chat-hint { font-size: 12px; color: #98a6b3; font-weight: 400; }
.messages { flex: 1; overflow: auto; padding: 18px 20px; }
.empty { height: 100%; display: grid; place-items: center; }
.msg { display: flex; margin-bottom: 14px; }
.msg.user { justify-content: flex-end; }
.bubble {
  max-width: 78%; border-radius: 12px; padding: 10px 14px; font-size: 14px;
  line-height: 1.65; word-break: break-word;
}
.msg.user .bubble { background: #409eff; color: #fff; border-top-right-radius: 3px; }
.msg.assistant .bubble { background: #fff; border: 1px solid #e4e7ed; border-top-left-radius: 3px; }
.typing { color: #98a6b3; }
.cursor { animation: blink 1s infinite; color: #409eff; }
@keyframes blink { 50% { opacity: 0; } }
.tool-panel { border: 1px dashed #c6d4e6; border-radius: 8px; margin-bottom: 8px; background: #f8fbff; }
.tool-head {
  display: flex; align-items: center; gap: 7px; padding: 6px 10px;
  cursor: pointer; font-size: 12.5px;
}
.tool-name { font-weight: 600; color: #1f6feb; }
.tool-args { color: #8a97a5; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 340px; }
.fold { margin-left: auto; transition: transform .2s; }
.fold.folded { transform: rotate(-90deg); }
.tool-body { border-top: 1px dashed #dce6f3; padding: 8px 10px; }
.tool-body pre {
  margin: 0; white-space: pre-wrap; word-break: break-all;
  font-size: 12px; color: #5a6b7d; max-height: 220px; overflow: auto;
}
.tool-running { color: #98a6b3; font-size: 12px; }
.input-bar { display: flex; gap: 10px; padding: 12px 14px; border-top: 1px solid #ebeef5; }
.md :deep(table) { border-collapse: collapse; margin: 6px 0; font-size: 13px; }
.md :deep(th), .md :deep(td) { border: 1px solid #dcdfe6; padding: 4px 9px; }
.md :deep(code) { background: #f2f6fc; padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }
.md :deep(pre code) { display: block; padding: 8px; overflow: auto; }
.md :deep(p) { margin: 4px 0; }
</style>
