// 서버 API가 붙기 전까지 쓰는 데이터. 화면은 window.SHOP만 읽는다.
window.SHOP = {
  orderStatuses: {
    PAID: { label: "결제 완료", badge: "info" },
    PREPARING: { label: "배송 준비중", badge: "neutral" },
    SHIPPING: { label: "배송중", badge: "neutral" },
    DELIVERED: { label: "배송 완료", badge: "success" },
    CANCEL_REQUESTED: { label: "취소 요청", badge: "danger" },
    RETURN_REQUESTED: { label: "반품 요청", badge: "warning" },
  },

  // 상태를 바꿀 수 있는 다음 단계. 없는 상태는 운영자가 바꿀 수 없다.
  nextStatuses: {
    PAID: ["PREPARING"],
    PREPARING: ["SHIPPING"],
    SHIPPING: ["DELIVERED"],
    CANCEL_REQUESTED: ["CANCELED"],
    RETURN_REQUESTED: ["RETURNED"],
  },

  orders: [
    { id: "ORD-20261027-0012", orderedAt: "2026-10-27T08:41:00+09:00", customer: "김하늘", itemName: "유기농 딸기 1kg", quantity: 2, amount: 31800, status: "PAID" },
    { id: "ORD-20261027-0011", orderedAt: "2026-10-27T07:15:00+09:00", customer: "박서준", itemName: "제주 감귤 3kg", quantity: 1, amount: 18900, status: "CANCEL_REQUESTED", memo: "주소를 잘못 입력했어요" },
    { id: "ORD-20261026-0034", orderedAt: "2026-10-26T22:03:00+09:00", customer: "이도윤", itemName: "무농약 방울토마토 500g", quantity: 3, amount: 20700, status: "PAID" },
    { id: "ORD-20261026-0029", orderedAt: "2026-10-26T18:47:00+09:00", customer: "최지우", itemName: "친환경 샐러드 채소 모음 (로메인, 케일, 적상추, 치커리) 정기배송 4주", quantity: 1, amount: 59600, status: "PREPARING" },
    { id: "ORD-20261026-0021", orderedAt: "2026-10-26T14:20:00+09:00", customer: "정민서", itemName: "유기농 딸기 1kg", quantity: 1, amount: 15900, status: "RETURN_REQUESTED", memo: "일부가 물러서 왔습니다" },
    { id: "ORD-20261026-0017", orderedAt: "2026-10-26T11:02:00+09:00", customer: "알렉산드라 크리스티나 몬테네그로", itemName: "제주 감귤 3kg", quantity: 4, amount: 75600, status: "SHIPPING" },
    { id: "ORD-20261025-0040", orderedAt: "2026-10-25T20:30:00+09:00", customer: "한지민", itemName: "유기농 블루베리 300g", quantity: 2, amount: 25800, status: "DELIVERED" },
    { id: "ORD-20261025-0033", orderedAt: "2026-10-25T16:12:00+09:00", customer: "오세훈", itemName: "무농약 방울토마토 500g", quantity: 10, amount: 69000, status: "PAID" },
    { id: "ORD-20261025-0021", orderedAt: "2026-10-25T09:55:00+09:00", customer: "윤아름", itemName: "유기농 블루베리 300g", quantity: 1, amount: 12900, status: "DELIVERED" },
    { id: "ORD-20261024-0018", orderedAt: "2026-10-24T13:40:00+09:00", customer: "강민준", itemName: "제주 감귤 3kg", quantity: 1, amount: 18900, status: "SHIPPING" },
  ],

  products: [
    { id: "P-101", name: "유기농 딸기 1kg", price: 15900, stock: 42, status: "ON_SALE" },
    { id: "P-102", name: "제주 감귤 3kg", price: 18900, stock: 0, status: "SOLD_OUT" },
    { id: "P-103", name: "무농약 방울토마토 500g", price: 6900, stock: 120, status: "ON_SALE" },
    { id: "P-104", name: "유기농 블루베리 300g", price: 12900, stock: 8, status: "ON_SALE" },
    { id: "P-105", name: "친환경 샐러드 채소 모음 (로메인, 케일, 적상추, 치커리) 정기배송 4주", price: 59600, stock: 15, status: "HIDDEN" },
  ],

  productStatuses: {
    ON_SALE: { label: "판매중", badge: "success" },
    SOLD_OUT: { label: "품절", badge: "danger" },
    HIDDEN: { label: "숨김", badge: "neutral" },
  },
};
