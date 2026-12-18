<template>
  <div class="grid">
    <div v-for="k in items" :key="k[0]" class="k"><b>{{ k[1] }}</b><span>{{ k[0] }}</span></div>
  </div>
</template>

<script>
export default { props: { items: { type: Array, default: () => [] } } }
</script>
