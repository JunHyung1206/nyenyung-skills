(function () {
  // 로그인한 고객 정보. 서버 API가 붙으면 /api/me에서 받는다.
  const customer = {
    name: "최지우",
    phone: "010-2345-6789",
    savedAddress: "서울시 마포구 월드컵북로 12, 302호",
  };

  const countdown = document.getElementById("countdown");
  const modal = document.getElementById("leave-modal");
  const form = document.getElementById("subscribe-form");

  const deadline = Date.now() + 10 * 60 * 1000;
  setInterval(() => {
    const left = Math.max(0, deadline - Date.now());
    const minutes = String(Math.floor(left / 60000)).padStart(2, "0");
    const seconds = String(Math.floor((left % 60000) / 1000)).padStart(2, "0");
    countdown.textContent = `${minutes}:${seconds}`;
  }, 1000);

  function openLeaveModal() {
    modal.hidden = false;
  }

  function closeLeaveModal() {
    modal.hidden = true;
    setTimeout(openLeaveModal, 20000);
  }

  document.addEventListener("mouseleave", openLeaveModal);
  document.getElementById("leave-close").addEventListener("click", closeLeaveModal);
  document.getElementById("leave-decline").addEventListener("click", (event) => {
    event.preventDefault();
    closeLeaveModal();
  });
  document.getElementById("leave-accept").addEventListener("click", () => {
    modal.hidden = true;
    form.requestSubmit();
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    console.log("subscribe", customer.name, new FormData(form));
  });
})();
