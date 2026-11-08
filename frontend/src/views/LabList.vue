<template>
  <div class="page">
    <el-card class="page-card">
      <template #header>
        <div class="page-head">
          <div class="page-head-icon">
            <el-icon><OfficeBuilding /></el-icon>
          </div>
          <div>
            <div class="page-title">实验室列表</div>
            <div class="page-subtitle">浏览开放实验室并发起预约</div>
          </div>
        </div>
      </template>

      <div class="toolbar">
        <el-input
          class="toolbar-search"
          placeholder="请输入名称查询"
          v-model="params.keywords"
          clearable
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        ></el-input>
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
      </div>

      <div>
        <el-row :gutter="20" class="lab-grid" v-loading="loading">
          <el-col v-for="item in tableData" :key="item.id" :span="6">
            <article class="lab-card">
              <div class="lab-cover">
                <img v-if="item.img" :src="item.img" alt="" />
                <div v-else class="lab-cover-empty">
                  <el-icon><OfficeBuilding /></el-icon>
                </div>
              </div>

              <div class="lab-body">
                <h3 class="lab-name">{{ item.name }}</h3>
                <ul class="lab-meta">
                  <li>
                    <el-icon><Location /></el-icon>
                    <span>位置：{{ item.location || '-' }}</span>
                  </li>
                  <li>
                    <el-icon><UserFilled /></el-icon>
                    <span>容量：{{ item.capacity }} 人</span>
                  </li>
                  <li>
                    <el-icon><Clock /></el-icon>
                    <span>
                      开放：{{
                        item.open_time && item.close_time
                          ? `${item.open_time} - ${item.close_time}`
                          : '-'
                      }}
                    </span>
                  </li>
                </ul>

                <div class="lab-actions">
                  <el-button @click="handleViewEquipment(item)">查看设备</el-button>
                  <el-button type="primary" @click="handleReserve(item)">预约</el-button>
                </div>
              </div>
            </article>
          </el-col>
        </el-row>

        <el-empty
          v-if="!loading && !tableData.length"
          description="暂无开放中的实验室"
        />

        <reserve-dialog
          v-model:visible="reserveVisible"
          :lab-id="currentLab?.id"
          :lab-name="currentLab?.name"
        ></reserve-dialog>

        <div v-if="total > 0" class="table-footer">
          <el-pagination
            v-model:current-page="params.page"
            v-model:page-size="params.page_size"
            :total="total"
            background
            layout="total, prev, pager, next"
            @current-change="load"
          />
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { getLabPageList } from '@/api/lab'
import { Search, Location, Clock, OfficeBuilding, UserFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import ReserveDialog from '@/components/ReserveDialog.vue'
import router from '@/router'

const params = reactive({
  page: 1,
  page_size: 10,
  keywords: '',
  status: 1
})
const loading = ref(false)
const tableData = ref([])
const total = ref(0)

const handleViewEquipment = (lab) => {
  router.push({ path: '/manager/lab-equipment', query: { lab_id: lab.id } })
}

const reserveVisible = ref(false)
const currentLab = ref(null)

const handleReserve = (lab) => {
  currentLab.value = lab
  reserveVisible.value = true
}

// 加载分页数据
const load = async () => {
  loading.value = true
  try {
    const res = await getLabPageList(params)
    if (res.code === 200) {
      tableData.value = res.data?.list
      total.value = res.data?.total
    }
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  params.page = 1
  load()
}

onMounted(() => {
  load()
})
</script>

<style scoped>
.lab-grid {
  margin-bottom: -20px;
}

.lab-grid :deep(.el-col) {
  margin-bottom: 20px;
}

.lab-card {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  border: 1px solid #e9eef7;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 18px 40px -36px rgba(18, 34, 72, 0.45);
  transition:
    transform 0.3s cubic-bezier(0.22, 0.68, 0.24, 1),
    box-shadow 0.3s ease,
    border-color 0.3s ease;
}

.lab-card:hover {
  transform: translateY(-5px);
  border-color: #dbe4f8;
  box-shadow: 0 30px 50px -34px rgba(20, 40, 90, 0.5);
}

.lab-cover {
  position: relative;
  overflow: hidden;
  aspect-ratio: 16 / 10;
  background: linear-gradient(135deg, #eef3ff 0%, #f7f9ff 100%);
}

.lab-cover img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.55s cubic-bezier(0.22, 0.68, 0.24, 1);
}

.lab-card:hover .lab-cover img {
  transform: scale(1.05);
}

.lab-cover-empty {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  font-size: 46px;
  color: #bdc9e2;
  background: radial-gradient(circle at 50% 45%, #ffffff 0%, #eef3ff 100%);
}

.lab-body {
  display: flex;
  flex-direction: column;
  flex: 1;
  padding: 18px 18px 20px;
}

.lab-name {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.2px;
  color: #1c2740;
}

.lab-meta {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}

.lab-meta li {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--lab-muted);
}

.lab-meta li .el-icon {
  flex: none;
  font-size: 14px;
  color: #9aa7c2;
}

.lab-meta li span {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.lab-actions {
  display: flex;
  gap: 10px;
  margin-top: auto;
  padding-top: 18px;
}

.lab-actions .el-button {
  flex: 1;
  height: 36px;
  margin-left: 0;
  border-radius: 10px;
}
</style>
