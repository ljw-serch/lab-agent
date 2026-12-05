<template>
  <div class="page ai-page">
    <div class="chat-card">
      <div class="chat-head">
        <div class="chat-head-avatar">
          <el-icon><MagicStick /></el-icon>
        </div>
        <div class="chat-head-copy">
          <div class="chat-head-title">AI智能助手</div>
          <div class="chat-head-subtitle">知识库问答 · 智能 Agent 预约</div>
        </div>
        <span class="chat-badge">Agent</span>
      </div>

      <div ref="listRef" class="chat-list">
        <div
          v-for="(item, index) in messages"
          :key="index"
          class="msg-row"
          :class="item.role"
        >
          <div class="msg-avatar">
            <el-icon v-if="item.role === 'assistant'"><MagicStick /></el-icon>
            <span v-else>{{ userInitial }}</span>
          </div>

          <div class="msg-main">
            <div class="msg-bubble">
              <div v-if="item.role === 'assistant' && item.status" class="msg-status">
                {{ item.status }}
              </div>

              <div
                v-if="item.role === 'assistant' && item.steps?.length"
                class="step-list"
              >
                <div v-for="(step, i) in item.steps" :key="i" class="step-item">{{ step }}</div>
              </div>

              <div class="msg-content" v-html="parseMarkdown(item.content)"></div>
            </div>

            <div v-if="item.pending" class="pending-card">
              <div class="pending-card__head">
                <el-icon><WarningFilled /></el-icon>
                <span>
                  待确认{{ item.pending.action_type === 'cancel_reservation' ? '取消' : '预约' }}操作
                </span>
              </div>
              <div class="pending-card__summary">{{ item.pending.summary }}</div>
              <div class="pending-card__hint">
                只有点击确认，后端才会真正执行；{{
                  item.pending.action_type === 'cancel_reservation' ? '取消' : '提交'
                }}前不会产生任何变更。
              </div>

              <div v-if="item.pending.state === 'pending'" class="pending-card__actions">
                <el-button
                  type="primary"
                  size="small"
                  :loading="item.pending.loading"
                  @click="handlePending(item, true)"
                >
                  确认提交
                </el-button>
                <el-button
                  size="small"
                  :disabled="item.pending.loading"
                  @click="handlePending(item, false)"
                >
                  取消
                </el-button>
              </div>
              <div
                v-else
                class="pending-card__result"
                :class="item.pending.state"
              >
                {{ item.pending.resultText }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="chat-composer">
        <div class="composer-box">
          <el-input
            v-model="input"
            type="textarea"
            :rows="2"
            resize="none"
            placeholder="问问实验室怎么预约、开放时间..."
            @keydown.enter.exact.prevent="handleSend"
            @keydown.enter.shift.stop
          ></el-input>
          <el-button
            class="send-btn"
            type="primary"
            :icon="Promotion"
            @click="handleSend"
            :loading="loading"
            >发送</el-button
          >
        </div>
        <div class="composer-hint">Enter 发送 · Shift + Enter 换行</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { chatApi } from '@/api/ai'
import { computed, ref, reactive, nextTick } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify' // 过滤危险的 HTML，防止 XSS 攻击
import { chatStreamApi } from '@/api/ai'
import { confirmPendingActionApi, rejectPendingActionApi } from '@/api/reservation'
import { MagicStick, Promotion, WarningFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useUser } from '@/utils/user'

const { userInfo } = useUser()
const userInitial = computed(() => userInfo.value?.name?.slice(0, 1) || '我')

const messages = ref([
  {
    role: 'assistant',
    content:
      '你好，我是实验室系统助手。可以问规则和开放实验室，也可以说「帮我预约明天下午的实验室」。我会先生成待确认操作，你在确认卡片里点击确认后才会真正提交。'
  }
])
const input = ref('')
const loading = ref(false)
const listRef = ref()

const scrollToBottom = () => {
  nextTick(() => {
    const elem = listRef.value
    if (elem) elem.scrollTop = elem.scrollHeight
  })
}

const handleSend = async () => {
  const text = input.value.trim()
  if (!text || loading.value) return

  messages.value.push({ role: 'user', content: text })
  input.value = ''
  loading.value = true
  scrollToBottom()

  // 必须用 reactive：普通对象 push 后再改字段，视图可能不更新
  const assistant = reactive({
    role: 'assistant',
    content: '', // 正文：靠 token 一点点拼
    status: '正在思考…', // 当前状态文案
    steps: [] // 过程流水，不进下次 history
  })
  messages.value.push(assistant)

  const history = messages.value
    .filter((item) => item.role === 'user' || item.role === 'assistant')
    .slice(0, -1) // 去掉刚插入的空助手，避免把空 content 送回去
    // 只保留 role/content；status、steps 丢掉
    .map(({ role, content }) => ({ role, content }))

  try {
    // 第二个参数是回调：每解析出一条 SSE 事件就进一次
    await chatStreamApi({ messages: history }, (evt) => {
      if (evt.type === 'status') {
        assistant.status = evt.message || '正在思考…'
      } else if (evt.type === 'tool_start') {
        const label = evt.label || evt.name || '工具'
        assistant.status = `正在${label}…`
        assistant.steps.push(`开始：${label}`)
      } else if (evt.type === 'tool_end') {
        const label = evt.label || evt.name || '工具'
        assistant.status = `${label}完成`
        assistant.steps.push(`完成：${label}`)
      } else if (evt.type === 'token') {
        assistant.content += evt.content || '' // 打字机：追加，不是覆盖
        assistant.status = '' // 开始出字后清掉「正在…」，避免叠在一起
      } else if (evt.type === 'pending_action') {
        // 后端生成的待确认操作：这里只记录，真正执行要用户点确认
        assistant.pending = {
          ...(evt.pending || {}),
          state: 'pending',
          loading: false,
          resultText: ''
        }
      } else if (evt.type === 'done') {
        assistant.status = ''
        // 注意：不要在这里再 append 一整段正文，否则会双份
      } else if (evt.type === 'error') {
        assistant.status = ''
        if (!assistant.content) {
          assistant.content = evt.message || '请求失败'
        }
        ElMessage.error(evt.message || '请求失败')
      }
      scrollToBottom()
    })
  } catch (err) {
    assistant.status = ''
    if (!assistant.content) {
      assistant.content = err.message || '网络异常'
    }
    ElMessage.error(err.message || '网络异常')
  } finally {
    loading.value = false
    assistant.status = ''
    scrollToBottom()
  }
}

// 用户点击确认/取消：身份由 JWT 决定，前端不再传任何预约参数
const handlePending = async (message, confirmed) => {
  const pending = message.pending
  if (!pending || pending.state !== 'pending' || pending.loading) return

  pending.loading = true
  try {
    if (confirmed) {
      await confirmPendingActionApi(pending.id)
      pending.state = 'confirmed'
      pending.resultText =
        pending.action_type === 'cancel_reservation'
          ? '已确认，预约已取消'
          : '已确认，预约已提交，等待管理员审核'
      ElMessage.success(pending.resultText)
    } else {
      await rejectPendingActionApi(pending.id)
      pending.state = 'rejected'
      pending.resultText = '已取消该待确认操作，未产生任何变更'
      ElMessage.info(pending.resultText)
    }
  } catch {
    // 请求拦截器已提示错误；保留待确认状态，允许用户重试
  } finally {
    pending.loading = false
    scrollToBottom()
  }
}
// 将 markdown 字符串转换为安全的 HTML 字符串
const parseMarkdown = (text) => {
  if (!text) return ''
  marked.setOptions({ breaks: true }) // 把 \n 转换成 <br>
  // 使用 marked 解析，然后用 DOMPurify 清理
  const rawHtml = marked.parse(text)
  return DOMPurify.sanitize(rawHtml)
}
</script>

<style scoped>
.ai-page {
  gap: 0;
}

.chat-card {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid #e9eef7;
  border-radius: 22px;
  background: #fff;
  box-shadow: 0 24px 54px -40px rgba(18, 34, 72, 0.45);
}

.chat-head {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px 24px;
  border-bottom: 1px solid var(--lab-line-soft);
  background: linear-gradient(180deg, #fbfcff 0%, #ffffff 100%);
}

.chat-head-avatar {
  display: grid;
  place-items: center;
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 14px;
  font-size: 22px;
  color: #fff;
  background: linear-gradient(135deg, #4d7bff 0%, #7c5cff 100%);
  box-shadow: 0 14px 26px -16px rgba(77, 92, 245, 0.9);
}

.chat-head-title {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.2px;
  color: #1c2740;
}

.chat-head-subtitle {
  margin-top: 4px;
  font-size: 12px;
  color: #8a96b3;
}

.chat-badge {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-left: auto;
  padding: 6px 12px;
  border: 1px solid #e5ebfa;
  border-radius: 999px;
  background: #f4f7ff;
  font-size: 11px;
  font-weight: 500;
  color: #5b6884;
}

.chat-badge::before {
  content: "";
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #1fae83;
  box-shadow: 0 0 0 3px rgba(31, 174, 131, 0.14);
}

.chat-list {
  height: clamp(380px, calc(100vh - 340px), 720px);
  padding: 26px 26px 12px;
  overflow-y: auto;
  background:
    radial-gradient(circle at 1px 1px, #eef2f9 1px, transparent 0) 0 0 / 22px 22px,
    #fbfcff;
}

.msg-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 20px;
}

.msg-row.user {
  flex-direction: row-reverse;
}

.msg-avatar {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  font-size: 15px;
  color: #fff;
  background: linear-gradient(135deg, #4d7bff 0%, #7c5cff 100%);
  box-shadow: 0 10px 20px -14px rgba(77, 92, 245, 0.85);
}

.msg-row.user .msg-avatar {
  border-radius: 50%;
  font-size: 13px;
  font-weight: 600;
  background: linear-gradient(135deg, #f6c453 0%, #e9a12a 100%);
  box-shadow: 0 10px 20px -14px rgba(233, 161, 42, 0.85);
}

.msg-main {
  display: flex;
  flex-direction: column;
  max-width: 72%;
}

.msg-row.user .msg-main {
  align-items: flex-end;
}

.msg-bubble {
  padding: 13px 16px;
  border: 1px solid #eaeff8;
  border-radius: 4px 16px 16px 16px;
  background: #fff;
  font-size: 13.5px;
  line-height: 1.75;
  color: #33405b;
  box-shadow: 0 10px 24px -22px rgba(19, 36, 80, 0.55);
}

.msg-row.user .msg-bubble {
  border-color: transparent;
  border-radius: 16px 4px 16px 16px;
  background: linear-gradient(135deg, #4d7bff 0%, #3a63f0 100%);
  color: #fff;
  box-shadow: 0 14px 28px -20px rgba(58, 99, 240, 0.85);
}

.msg-status {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 8px;
  font-size: 11.5px;
  color: #8a96b3;
}

.msg-status::before {
  content: "";
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--el-color-primary);
  animation: status-pulse 1.2s ease-in-out infinite;
}

@keyframes status-pulse {
  0%,
  100% {
    opacity: 0.35;
    transform: scale(0.85);
  }
  50% {
    opacity: 1;
    transform: scale(1);
  }
}

.step-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
  padding: 8px 11px;
  border: 1px dashed #e1e9fb;
  border-radius: 10px;
  background: #f6f9ff;
}

.step-item {
  position: relative;
  padding-left: 11px;
  font-size: 11px;
  line-height: 1.6;
  color: #8a96b3;
}

.step-item::before {
  content: "";
  position: absolute;
  top: 8px;
  left: 0;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #a9beff;
}

.chat-composer {
  padding: 16px 24px 22px;
  border-top: 1px solid var(--lab-line-soft);
  background: #fff;
}

.composer-box {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  padding: 10px 10px 10px 16px;
  border: 1px solid #e4eaf6;
  border-radius: 16px;
  background: #fbfcff;
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease,
    background-color 0.2s ease;
}

.composer-box:focus-within {
  border-color: #c3d2ff;
  background: #fff;
  box-shadow: 0 0 0 4px rgba(63, 107, 255, 0.08);
}

.composer-box :deep(.el-textarea__inner) {
  padding: 6px 0;
  border: none;
  background: transparent;
  box-shadow: none !important;
  font-size: 13.5px;
  line-height: 1.7;
}

.send-btn.el-button {
  flex: none;
  height: 42px;
  padding: 0 20px;
  border-radius: 12px;
}

.composer-hint {
  margin-top: 10px;
  text-align: right;
  font-size: 11px;
  letter-spacing: 0.2px;
  color: #a5afc4;
}

.pending-card {
  margin-top: 10px;
  padding: 14px 16px;
  border: 1px solid #ffe1b8;
  border-radius: 14px;
  background: linear-gradient(180deg, #fffdf7 0%, #fff9ee 100%);
  box-shadow: 0 12px 26px -24px rgba(180, 120, 20, 0.6);
}

.pending-card__head {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  color: #a9690a;
}

.pending-card__summary {
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.7;
  color: #4a3a22;
  word-break: break-all;
}

.pending-card__hint {
  margin-top: 6px;
  font-size: 11.5px;
  color: #a08a68;
}

.pending-card__actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

.pending-card__result {
  margin-top: 10px;
  font-size: 12px;
  font-weight: 600;
  color: #1fae83;
}

.pending-card__result.rejected {
  color: #98a2b8;
}

</style>
