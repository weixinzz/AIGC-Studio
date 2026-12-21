import vue from '@vitejs/plugin-vue'
export default {plugins:[vue()],build:{rollupOptions:{output:{assetFileNames:'assets/[name][extname]'}},outDir:'../artifacts/web',emptyOutDir:true}}
