# ShopKart

Multi-seller e-commerce: React + Tailwind (frontend), Django REST + PostgreSQL (backend), Cloudinary (images).
Roles: Customer, Seller, Delivery Partner, Staff, Admin. Payment: COD. Commission: 10%.

```
ShopKart/
├── backend/    Django, DRF, JWT, PostgreSQL, Cloudinary
│   ├── config/         settings.py, urls.py
│   └── apps/           users, products, sellers, orders, delivery
└── frontend/   React (Vite) + Tailwind
    └── src/            pages, components, api, context, hooks, utils
```

## Step 1 + Step 2 chalaiba

### A. Database (Step 2 re custom User model asila, tenu database naya hebaku padibe)

Step 1 re `migrate` chalai thile aga database ku khali kara. pgAdmin Query Tool re:
```sql
DROP DATABASE IF EXISTS shopkart;
CREATE DATABASE shopkart;
```
(Aga chalaini hele kebal `CREATE DATABASE shopkart;`. Kichhi data nahi, tenu dar nahi.)

### B. Backend
Terminal `backend` folder re.

| | Windows (PowerShell) | Mac / Linux |
|---|---|---|
| venv baneiba (aga baneichu hele skip) | `python -m venv venv` | `python3 -m venv venv` |
| activate | `venv\Scripts\activate` | `source venv/bin/activate` |

```bash
pip install -r requirements.txt
```
`.env` file (Step 1 re baneichu, sehi achhi). Naha hele `.env.example` copy kari bhara.

```bash
python manage.py migrate
python manage.py createsuperuser      # email, full name, password. Eha Admin role pain.
python manage.py runserver
```

### C. Frontend
```bash
cd frontend
npm install
npm run dev
```
`http://localhost:5173` kholi **Sign up** re account baneia, login kara.

## Role kemiti test kariba
1. Customer: Sign up re role=Customer, login hela sathe sathe kama kare.
2. Seller / Delivery: Sign up re role chuna. Login hue, kintu Profile re "Approval pending" dekhibe.
3. Approve: `http://localhost:8000/admin/` re Admin account re login, Users re user chuna, Action re "Selected user ku approve kara".
4. Staff: Admin panel re "Add user" re role=staff, is_approved tick kari baneiba. (Staff kebal Admin baneibe, nije register kari paribe nahi.)

## API (Step 2)
| Method | URL | Kama |
|---|---|---|
| POST | /api/auth/register/ | Naya account |
| POST | /api/auth/login/ | Login. access token body re, refresh httpOnly cookie re |
| POST | /api/auth/refresh/ | Naya access token (cookie ru) |
| POST | /api/auth/logout/ | Refresh token bekar kare |
| GET/PATCH | /api/auth/me/ | Nija profile |
| POST | /api/auth/change-password/ | Password change |
| GET | /api/health/ | Backend ebam DB check |

## Tests
```bash
cd backend
python manage.py test --settings=config.settings_test
```
18 ta test (register, role escalation block, login, refresh rotation, logout, rate limit, permissions).

## Security (ebe parjyanta)
- Sabu secret `.env` re. `.gitignore` re `.env` achhi
- Password hash hoi save hue. Min 8, common password block
- Access token 15 minute, memory re rahe (localStorage re nahi)
- Refresh token httpOnly cookie re (JavaScript padhi paribe nahi), 7 din, rotation sahita, purani token blacklist
- Logout re refresh token blacklist hue
- Login/Register re 10/min limit (brute force block). Anya API re anon 60/min, user 240/min
- Kebal Customer/Seller/Delivery self-register kari paribe. Admin/Staff register hela nahi. Extra field (is_superuser, is_approved) pathaile bi ignore
- Profile edit re role, is_approved badali paribe nahi
- Seller/Delivery approval na hele permission class (IsSeller, IsDeliveryPartner) block kare
- CORS kebal frontend URL ku. DEBUG=False hele HTTPS redirect, secure cookies, HSTS on
- Frontend ra role check kebal UI pain. Asali surakhya backend permission class re

## GitHub re upload

Pratham https://github.com/new re **private** repo baneia (naam: `shopkart`). README/.gitignore add karimu nahi.
Tarapare `ShopKart` folder (jehi re `backend` ebam `frontend` achhi) re terminal khola:

```bash
git init
git add .
git status          # .env, venv, node_modules dekhile STOP kara, .gitignore thik kara
git commit -m "ShopKart: setup and auth"
git branch -M main
git remote add origin https://github.com/TUMARA_USERNAME/shopkart.git
git push -u origin main
```
Password re GitHub Personal Access Token (Settings > Developer settings > Tokens) dia, na GitHub Desktop use kara.
Pratyek step sesa hele: `git add . && git commit -m "Step N: ..." && git push`.

## Roadmap
1. Project setup (hela)
2. Custom User + roles + JWT login/register (hela)
3. Category, Product, Cloudinary images
4. Seller panel
5. Cart, Wishlist, Address
6. Order + Checkout (COD)
7. Delivery partner flow + tracking
8. Staff + Admin dashboard
9. Reviews, search, filters
10. Deployment
