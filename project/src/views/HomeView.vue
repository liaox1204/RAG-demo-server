<script setup>
import { ref } from "vue";
import axios from "axios";

// 绑定查询内容
let question = ref("");
// 存储会话记录
let cendList = ref([]);
// 状态
let zt = ref(false);
let decision = ref("");
// 处理查询
function handleSearch() {
  cendList.value.push({
    role: "user",
    content: question.value,
  });
  let params = {
    question: question.value,
  };
  axios.post("/chat", params).then((res) => {
    if (res.data.code == 200) {
      cendList.value.push({
        role: "assistant",
        content: res.data.answer,
      });
    } else if (res.data.code == 201) {
      zt.value = true;
    }
  });
  question.value = "";
}
function del() {
  let params = {
    decision: decision.value,
  };
  zt.value = false;
  axios.post("/chat/get", params).then((res) => {
    cendList.value.push({
      role: "assistant",
      content: res.data,
    });
  });
}
</script>

<template>
  <div class="home-page">
    <div>
      <h1>欢迎欢迎使用小包</h1>
    </div>
    <div class="home-page-content">
      <div
        v-for="item in cendList"
        :key="item.role"
        :class="item.role == 'user' ? 'user' : 'assistant'"
      >
        <div>{{ item.role == 'user' ? "用户" : "小包" }}</div>
        <div>{{ item.content }}</div>
      </div>
      <div v-if="zt">
        <h1>您确定要删除嘛</h1>
        <el-button @click="(decision = 'approve'), del()">删除</el-button>
        <el-button @click="(decision = 'reject'), del()">取消</el-button>
      </div>
    </div>
    <div>
      <el-input
        v-model="question"
        placeholder="请输入查询内容"
        class="input"
      ></el-input>
      <el-button @click="handleSearch">查询</el-button>
    </div>
  </div>
</template>

<style scoped>
.home-page {
  width: 800px;
  margin: 0 auto;
}
.home-page h1 {
  text-align: center;
}
.home-page-content {
  height: 900px;
}
.input {
  width: 92%;
}
.user {
  display: flex;
  flex-direction: row-reverse;
}
.assistant {
  width: 70%;
}
</style>
