(function () {
  const { products, productStatuses } = window.SHOP;
  const rows = document.getElementById("product-rows");
  const search = document.getElementById("product-search");
  const statusFilter = document.getElementById("product-status");
  const won = new Intl.NumberFormat("ko-KR");

  function render() {
    const keyword = search.value.trim();
    const status = statusFilter.value;
    const visible = products.filter((p) =>
      (!keyword || p.name.includes(keyword)) && (!status || p.status === status));

    if (visible.length === 0) {
      rows.innerHTML = '<tr><td colspan="4" class="empty">조건에 맞는 상품이 없습니다.</td></tr>';
      return;
    }

    rows.innerHTML = visible.map((p) => {
      const s = productStatuses[p.status];
      return `<tr>
        <td>${p.name}</td>
        <td class="num">${won.format(p.price)}원</td>
        <td><span class="badge badge-${s.badge}">${s.label}</span></td>
        <td class="num"><button class="btn btn-sm" type="button">수정</button></td>
      </tr>`;
    }).join("");
  }

  search.addEventListener("input", render);
  statusFilter.addEventListener("change", render);
  render();
})();
