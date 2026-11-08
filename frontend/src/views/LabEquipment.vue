<template>
  <div class="page">
    <el-card class="page-card">
      <template #header>
        <div class="page-head page-head-row">
          <div class="page-head-main">
            <div class="page-head-icon">
              <el-icon><OfficeBuilding /></el-icon>
            </div>
            <div>
              <div class="page-title">{{ lab?.name || '实验室' }}设备列表</div>
              <div class="page-subtitle">查看实验室设备并发起预约</div>
            </div>
          </div>
          <div class="page-head-actions">
            <el-button type="primary" @click="handlReserveLab">预约实验室</el-button>
            <el-button @click="router.push('/manager/lablist')">返回实验室列表</el-button>
          </div>
        </div>
      </template>

      <div v-if="lab" class="lab-banner">
        <div class="lab-banner-desc">
          <span class="banner-label">简介</span>
          <p>{{ lab.description || '暂无简介' }}</p>
        </div>
        <div class="lab-banner-meta">
          <span class="meta-chip">
            <el-icon><Location /></el-icon>
            {{ lab.location || '-' }}
          </span>
          <span class="meta-chip">
            <el-icon><UserFilled /></el-icon>
            容纳 {{ lab.capacity }} 人
          </span>
          <span class="meta-chip">
            <el-icon><Clock /></el-icon>
            开放：{{
              lab.open_time && lab.close_time ? `${lab.open_time} - ${lab.close_time}` : '-'
            }}
          </span>
        </div>
      </div>

      <el-table :data="tableData" style="width: 100%" v-loading="loading">
        <el-table-column prop="img" label="图片" width="100">
          <template #default="{ row }">
            <div class="cell-thumb-wrap">
              <el-image
                v-if="row.img"
                class="cell-thumb"
                :src="row.img"
                :preview-src-list="[row.img]"
                :preview-teleported="true"
                alt=""
              />
              <div v-else class="cell-thumb cell-thumb-empty">
                <el-icon><Picture /></el-icon>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="设备名称" />

        <el-table-column prop="spec" label="型号规格" />
        <el-table-column prop="quantity" label="数量" width="80" />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">
              {{ row.status === 1 ? '正常' : '维修' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button
              :disabled="!row.status"
              type="primary"
              text
              bg
              @click="handleReserveEquipment(row)"
              >预约</el-button
            >
          </template>
        </el-table-column>
      </el-table>

      <reserve-dialog
        v-model:visible="reserveVisible"
        :lab-id="lab?.id"
        :lab-name="lab?.name"
        :equipment-id="currentEquipment?.id"
        :equipment-name="currentEquipment?.name"
      ></reserve-dialog>

      <div v-if="total > 0" class="table-footer">
        <el-pagination
          v-model:current-page="params.page"
          v-model:page-size="params.pageSize"
          :total="total"
          background
          layout="total, prev, pager, next"
          @current-change="loadEquipment"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { getLab } from '@/api/lab'
import { ElMessage } from 'element-plus'
import { ref, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ReserveDialog from '@/components/ReserveDialog.vue'
import { getEquipmentPageList } from '@/api/equipment'
import { Location, UserFilled, Clock, OfficeBuilding, Picture } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()

const lab = ref(null)
const params = {
  page: 1,
  page_size: 10,
  lab_id: Number(route.query.lab_id) // "8" -> 8
}
const loading = ref(false)
const tableData = ref([])
const total = ref(0)

const reserveVisible = ref(false)
const currentEquipment = ref(null)

const handlReserveLab = () => {
  currentEquipment.value = null
  reserveVisible.value = true
}

const handleReserveEquipment = (row) => {
  currentEquipment.value = row
  reserveVisible.value = true
}

const loadLab = async () => {
  if (!params.lab_id) {
    ElMessage.error('缺少实验室查询条件 [lab_id]')
    return
  }
  const res = await getLab(params.lab_id)
  if (res.code === 200) {
    lab.value = res.data
  }
}

// 加载设备分页数据
const loadEquipment = async () => {
  loading.value = true
  try {
    const res = await getEquipmentPageList(params)
    if (res.code === 200) {
      tableData.value = res.data?.list
      total.value = res.data?.total
    }
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadLab()
  loadEquipment()
})
</script>

<style scoped>
.page-head-row {
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
}

.page-head-main {
  display: flex;
  align-items: center;
  gap: 13px;
  min-width: 0;
}

.page-head-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.lab-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
  padding: 18px 20px;
  border: 1px solid #e5ebfa;
  border-radius: 16px;
  background:
    radial-gradient(90% 120% at 100% 0%, rgba(106, 92, 245, 0.08) 0%, rgba(106, 92, 245, 0) 60%),
    linear-gradient(135deg, #f6f9ff 0%, #f2f6ff 100%);
}

.lab-banner-desc {
  min-width: 200px;
  max-width: 560px;
}

.banner-label {
  display: inline-block;
  margin-bottom: 6px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 1.4px;
  color: #8a96b3;
}

.lab-banner-desc p {
  font-size: 13px;
  line-height: 1.7;
  color: #44506b;
}

.lab-banner-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border: 1px solid #e2e9f8;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.8);
  font-size: 12px;
  color: #5b6884;
}

.meta-chip .el-icon {
  font-size: 13px;
  color: #7c8db5;
}

.cell-thumb-wrap {
  display: flex;
  align-items: center;
  min-height: 48px;
}

.cell-thumb-empty {
  display: grid;
  place-items: center;
  font-size: 20px;
  color: #b6c2da;
  background: #f4f7fd;
}
</style>
