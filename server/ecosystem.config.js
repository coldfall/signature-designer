module.exports = {
  apps: [{
    name: 'signpad-server',
    script: 'dist/index.js',
    cwd: '/www/wwwroot/signcreator.wedigitals.cn',
    instances: 1,
    autorestart: true,
    watch: false,
    max_memory_restart: '200M',
    env: {
      NODE_ENV: 'production',
      PORT: 3000,
      SIGNPAD_DIR: '/www/wwwroot/signcreator.wedigitals.cn/signpad',
      TEMPLATE_PATH: '/www/wwwroot/signcreator.wedigitals.cn/templates/signpad-template.html',
      BASE_URL: 'https://signcreator.wedigitals.cn'
    },
    error_file: '/www/wwwroot/signcreator.wedigitals.cn/logs/error.log',
    out_file: '/www/wwwroot/signcreator.wedigitals.cn/logs/out.log',
    log_date_format: 'YYYY-MM-DD HH:mm:ss',
    merge_logs: true
  }]
};
