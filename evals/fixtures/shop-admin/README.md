# shop-admin

소규모 쇼핑몰 운영자가 쓰는 관리자 화면이다. 빌드 없이 정적 HTML·CSS·JS로 만든다.

## 실행

```bash
python3 -m http.server 8000
```

브라우저에서 `http://localhost:8000/products.html`을 연다. 데스크톱(1280px 이상)에서만 쓴다.

## 구성

| 경로 | 내용 |
|---|---|
| `products.html` | 상품 목록 |
| `dashboard.html` | 대시보드 (AI로 만든 시안을 옮긴 화면) |
| `subscribe.html` | 고객에게 보이는 샐러드 정기배송 구독 화면 (마케팅팀 시안, 모바일 우선) |
| `css/tokens.css` | 색·간격·글자 크기 변수 |
| `css/components.css` | 버튼, 입력창, 카드, 뱃지, 표 |
| `css/layout.css` | 사이드바와 상단 바 |
| `js/data.js` | 서버 API가 붙기 전까지 쓰는 주문·상품 데이터와 상태 이름 |

새 화면은 `products.html`처럼 `layout.css`의 틀 안에 만든다.
