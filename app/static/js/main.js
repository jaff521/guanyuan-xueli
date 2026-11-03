/**
 * 客户端轻量交互与安全辅助脚本
 */
document.addEventListener("DOMContentLoaded", function () {
    const form = document.querySelector(".search-form");
    if (form) {
        form.addEventListener("submit", function (e) {
            const submitBtn = form.querySelector(".btn-submit");
            if (submitBtn) {
                submitBtn.innerText = "正在安全核验中...";
                submitBtn.disabled = true;
                // 防止极端网络下持续锁死
                setTimeout(() => { submitBtn.disabled = false; submitBtn.innerText = "提　交"; }, 5000);
            }
        });
    }
});
