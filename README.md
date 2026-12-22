# ShopKart

Multi-seller e-commerce platform.
**Stack:** React + Tailwind (frontend), Django REST Framework + PostgreSQL (backend), Cloudinary (images).
**Roles:** Customer, Seller, Delivery Partner, Staff, Admin. **Payment:** Cash on Delivery. **Commission:** 10%.

```
ShopKart/
├── backend/    Django, DRF, JWT, PostgreSQL, Cloudinary
│   ├── config/         settings.py, urls.py
│   └── apps/           users, products, sellers, orders, delivery, reviews
└── frontend/   React (Vite) + Tailwind
    └── src/            pages, components, api, context, hooks, utils
```

## Running the project (Windows, Mac and Linux)

### 1. Database
Create the database once (pgAdmin Query Tool, or `psql -U postgres`):
```sql
CREATE DATABASE shopkart;
```
If you already ran Step 1 migrations before Step 2 existed, reset it first:
```sql
DROP DATABASE IF EXISTS shopkart;
CREATE DATABASE shopkart;
```

### 2. Backend
Open a terminal in the `backend` folder.

| | Windows (PowerShell) | Mac / Linux |
|---|---|---|
| Create venv (once) | `python -m venv venv` | `python3 -m venv venv` |
| Activate | `venv\Scripts\activate` | `source venv/bin/activate` |

On Windows, if activation is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

```bash
pip install -r requirements.txt
```

Create your `.env` file from the example and fill it in (DB password, Cloudinary keys, a new SECRET_KEY, and a FIELD_ENCRYPTION_KEY):
- Windows: `copy .env.example .env`
- Mac / Linux: `cp .env.example .env`

Generate the two keys (run each, paste the output into `.env`):
```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"          # SECRET_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"            # FIELD_ENCRYPTION_KEY
```
`FIELD_ENCRYPTION_KEY` encrypts sellers' PAN and bank account numbers. **Keep a safe copy of it.** If it is lost or changed, those encrypted values cannot be read again. It is optional while `DEBUG=True` (a key is derived from SECRET_KEY) but required in production.

```bash
python manage.py migrate
python manage.py seed_categories      # starter categories (safe to run again)
python manage.py createsuperuser      # creates your first Admin account (email + password)
python manage.py runserver
```

### 3. Frontend
Needs **Node.js 22 LTS** (20.19 or newer also works). Check with `node -v`.
In a second terminal:
```bash
cd frontend
# Windows: copy .env.example .env      Mac/Linux: cp .env.example .env
npm install
npm run dev
```
Open http://localhost:5173

## The Admin Panel
ShopKart has its **own Admin Panel** (React, separate sidebar layout). Django's built-in admin site is **turned off**.

Log in at http://localhost:5173/login with the account from `createsuperuser`. Admins and Staff land in the Admin Panel (`/admin`) automatically.

| Page | What you can do | Staff | Admin |
|---|---|---|---|
| Dashboard | Numbers, and what needs attention (pending sellers, delivery partners, products) | yes | yes |
| Users | Search and filter; approve or revoke Sellers and Delivery Partners; block or unblock accounts (blocked users are logged out immediately) | Customers, Sellers, Delivery | plus Staff |
| Users > Add staff member | Create a Staff account | no | yes |
| Product Review | Approve or reject seller products (rejection needs a reason) | yes | yes |
| Users > Store (sellers) | See the store, pickup address, masked PAN/bank details, and the seller's commission rate | view | view and change commission |
| Categories | Add, rename, move, hide/show, change image | yes | yes, and delete (only if unused) |

Admin accounts can only be created from the server with `createsuperuser`, and nobody can edit an Admin account (or their own account) from the panel.

## How to try everything
1. **Customer:** sign up with role Customer and browse the home page.
2. **Seller:** sign up with role Seller. Then log in as Admin, open **Users**, tick "Waiting for approval", and click **Approve**.
3. As the approved seller, open **My Store** and fill in the store name, pickup address and phone. (Bank details are optional for now and ask for your password.) Then open **My Products > Add product**, save it, and upload 1 to 6 images (they go to Cloudinary).
4. **Staff:** log in as Admin, open **Users > Add staff member**. Staff log in and see the same panel with fewer powers.
5. As Admin or Staff, open **Product Review** and approve the product. It now appears on the home page for everyone.
6. Create categories first in **Categories** (or run `python manage.py seed_categories`).
7. **Shopping:** log in as a Customer. Tap the heart on a product to save it (**Wishlist**), open a product and press **Add to cart**, then open **Cart** to change quantities. Save your delivery addresses from **Profile > Manage my delivery addresses**. Then open **Cart > Proceed to checkout**, pick an address and press **Place order** (Cash on Delivery). Track it under **My Orders**.
8. **Orders as a seller:** open **Orders** in the top bar, then **Confirm order** and **Mark as packed**. **Earnings** shows what you have earned (delivered orders) and what is pending. Staff and Admin see every order under **Orders** in the Admin Panel. Once a delivery partner delivers the parcel, the money moves from "pending" to "earned". As Admin, open **Partner Cash** to record cash a partner handed over, **Seller Payouts** to record a bank transfer, and **Reports** for sales numbers.
10. **Reviews:** as a Customer with a delivered order, open the product and press **Write a review** (or use **Rate and review** on the order page). The seller answers under **Reviews** in the top bar. Staff and Admin moderate under **Reviews** in the Admin Panel.
9. **Delivery partner:** sign up with role Delivery Partner and get approved by Admin. Open **Find Parcels**, press **Take this parcel** on a packed parcel, then in **My Deliveries**: **I picked it up**, **Start delivery**. The customer now sees a 6 digit code on their order page (it refreshes by itself every 15 seconds). Ask the customer for the code at the door, type it, and press **Confirm delivery and cash received**.

## API reference

### Auth
| Method | URL | Purpose |
|---|---|---|
| POST | /api/auth/register/ | Create an account |
| POST | /api/auth/login/ | Log in. Access token in body, refresh token in httpOnly cookie |
| POST | /api/auth/refresh/ | New access token (from cookie) |
| POST | /api/auth/logout/ | Invalidate the refresh token |
| GET/PATCH | /api/auth/me/ | Own profile |
| POST | /api/auth/change-password/ | Change password |
| GET | /api/health/ | Backend and database check |

### Catalogue (public, no login)
| Method | URL | Purpose |
|---|---|---|
| GET | /api/categories/ | All categories (flat list with `parent`) |
| GET | /api/products/ | Products. Query: `search`, `category` (slug), `min_price`, `max_price`, `brand`, `in_stock`, `ordering` (`price`, `-price`, `-created_at`), `page` |
| GET | /api/products/<slug>/ | Product detail with images |

### Customer: cart, wishlist, addresses (customers only)
| Method | URL | Purpose |
|---|---|---|
| GET | /api/cart/ | The cart with live prices, totals, and a flag on lines that cannot be bought |
| POST | /api/cart/items/ | `{"product_id": 5, "quantity": 2}` adds, or increases if already in the cart |
| PATCH | /api/cart/items/<id>/ | `{"quantity": 3}` |
| DELETE | /api/cart/items/<id>/ | Remove a line |
| DELETE | /api/cart/ | Empty the cart |
| GET | /api/wishlist/ | Saved products (cards), newest first |
| GET | /api/wishlist/ids/ | Ids of saved products (for the heart icons) |
| POST | /api/wishlist/ | `{"product_id": 5}` (saving twice is harmless) |
| DELETE | /api/wishlist/<product_id>/ | Remove |
| GET/POST | /api/addresses/ | Saved delivery addresses / add one (the first becomes the default) |
| PATCH/DELETE | /api/addresses/<id>/ | Edit (`{"is_default": true}` makes it the default) / delete |

### Orders (Step 6)
| Method | URL | Who | Purpose |
|---|---|---|---|
| POST | /api/orders/ | Customer | `{"address_id": 3}` places a COD order from the cart. Rate limited (10 per minute) |
| GET | /api/orders/ | Customer | My orders, newest first |
| GET | /api/orders/<number>/ | Customer | One of my orders (others get 404) |
| POST | /api/orders/shipments/<number>/cancel/ | Customer | Cancel one package while it is Placed or Confirmed. Body: `{"reason": "optional"}` |
| GET | /api/seller/orders/?status=&search=&page= | Seller | My packages only. Shows customer name, city, state and pincode (no phone or street) |
| POST | /api/seller/orders/<number>/confirm/ | Seller | Placed to Confirmed |
| POST | /api/seller/orders/<number>/pack/ | Seller | Confirmed to Packed |
| POST | /api/seller/orders/<number>/cancel/ | Seller | `{"reason": "required"}` while Placed or Confirmed |
| GET | /api/seller/earnings/ | Seller | `earned` (delivered), `pending`, `cancelled` totals, after commission |
| GET | /api/admin/orders/?status=&search=&page= | Staff, Admin | All packages with full address, customer, seller and money split |
| POST | /api/admin/orders/<number>/cancel/ | Staff, Admin | `{"reason": "required"}`. Also works on Packed |

`<number>` for seller and admin URLs is the **package (shipment) number**, like `SK261220483920-1`.

### Delivery partner (approved delivery partners only)
| Method | URL | Purpose |
|---|---|---|
| GET | /api/delivery/available/?search= | Packed parcels nobody has taken. Only cities and pincodes are shown |
| POST | /api/delivery/<number>/claim/ | Take a parcel (first come, first served; max `MAX_ACTIVE_DELIVERIES` at once) |
| POST | /api/delivery/<number>/release/ | Give it back (only before pickup) |
| POST | /api/delivery/<number>/pickup/ | Packed to Shipped. Customer details unlock now |
| POST | /api/delivery/<number>/start/ | Shipped to Out for delivery. The customer's code is created |
| POST | /api/delivery/<number>/deliver/ | `{"otp": "123456"}` Delivered. Records the cash and the partner fee |
| GET | /api/delivery/mine/?status=active\|delivered\|... | My parcels |
| GET | /api/delivery/summary/ | Holding, today and all time: parcels, cash collected, fees earned |
| POST | /api/admin/orders/<number>/reset-otp/ | Staff/Admin: new code and unlock a parcel |

### Money and reports (Step 8)
| Method | URL | Who | Purpose |
|---|---|---|---|
| GET | /api/admin/cash/ | Staff, Admin | Every delivery partner: cash collected, handed over, still in hand |
| GET/POST | /api/admin/cash/<partner id>/deposits/ | Staff, Admin | History / record cash received `{"amount": 500, "note": ""}`. Cannot exceed what the partner holds |
| GET | /api/admin/payouts/ | Staff, Admin | Every seller: earned, paid, still to pay, masked bank details |
| GET | /api/admin/payouts/<seller id>/ | Staff, Admin | Payout history |
| POST | /api/admin/payouts/<seller id>/ | **Admin only** | `{"amount": 900, "reference": "UTR123"}`. Needs bank details, cannot exceed the balance |
| GET | /api/admin/reports/?days=30 | Staff, Admin | Daily sales, totals, top sellers and products, money owed (1 to 365 days) |
| GET | /api/admin/reports/export/?days=30 | **Admin only** | Delivered parcels as a CSV file |
| GET | /api/seller/payouts/ | Seller | What I have been paid |
| GET | /api/delivery/deposits/ | Partner | My cash balance and deposits |

### Reviews and ratings (Step 9)
| Method | URL | Who | Purpose |
|---|---|---|---|
| GET | /api/products/<slug>/reviews/?rating=&ordering=&page= | Anyone | Visible reviews plus `summary` (average, count, 1 to 5 star breakdown) |
| POST | /api/products/<slug>/reviews/ | Customer | `{"rating": 5, "title": "", "comment": ""}`. Only after a delivered order of that product. One per product |
| GET | /api/products/<slug>/reviews/mine/ | Customer | `can_review` and my review (with the hide reason if hidden) |
| PATCH/DELETE | /api/reviews/<id>/ | Customer | Edit or delete my own review (others get 404) |
| GET | /api/seller/reviews/?replied=true\|false&rating= | Seller | Reviews of my own products |
| POST/DELETE | /api/seller/reviews/<id>/reply/ | Seller | `{"reply": "..."}` answer (also edits) or remove my reply |
| GET | /api/admin/reviews/?is_visible=&rating=&search= | Staff, Admin | All reviews, including hidden, with customer details |
| POST | /api/admin/reviews/<id>/hide/ , /unhide/ | Staff, Admin | Hide needs `{"reason": "..."}` |
| DELETE | /api/admin/reviews/<id>/reply/ | Staff, Admin | Remove a seller reply that breaks the rules |

Product lists also return `rating_average` and `rating_count`, and support `?min_rating=4` and `?ordering=-rating_average`.

### Store pages (public)
| Method | URL | Purpose |
|---|---|---|
| GET | /api/stores/<slug>/ | Public store page details (name, about, logo, city, product count) |
| GET | /api/products/?store=<slug> | A store's products |

### Seller store (approved sellers only)
| Method | URL | Purpose |
|---|---|---|
| GET | /api/seller/store/ | Own store (404 until created). PAN and account number come back masked only |
| PUT | /api/seller/store/ | Create the store or save the whole form (multipart, optional `logo`, `remove_logo`) |
| PATCH | /api/seller/store/ | Change some fields. Adding or changing PAN or bank details needs `password` |

### Seller products (approved sellers only)
| Method | URL | Purpose |
|---|---|---|
| GET/POST | /api/seller/products/ | Own products / create (starts as `pending`) |
| GET/PATCH | /api/seller/products/<id>/ | View / edit own product |
| POST | /api/seller/products/<id>/images/ | Upload an image (multipart: `image`, `alt`) |
| PATCH/DELETE | /api/seller/products/<id>/images/<image_id>/ | Make main image / delete |

### Admin Panel (Staff and Admin)
| Method | URL | Who | Purpose |
|---|---|---|---|
| GET | /api/admin/stats/ | Staff, Admin | Dashboard numbers |
| GET | /api/admin/users/ | Staff, Admin | Users. Query: `role`, `is_approved`, `is_active`, `search`, `page`. Staff do not see Staff/Admin accounts |
| POST | /api/admin/users/ | Admin | Create a Staff member |
| PATCH | /api/admin/users/<id>/ | Staff, Admin | `{"is_approved": true}` and/or `{"is_active": false}`. Only these two fields can change |
| GET/POST | /api/admin/categories/ | Staff, Admin | All categories (including hidden) / create |
| PATCH | /api/admin/categories/<id>/ | Staff, Admin | Rename, move, hide, change image |
| DELETE | /api/admin/categories/<id>/ | Admin | Delete (only if no products or sub categories) |
| GET | /api/admin/users/<id>/store/ | Staff, Admin | A seller's store details (PAN and account number masked) |
| PATCH | /api/admin/users/<id>/store/ | Admin | `{"commission_percent": 12.5}` (0 to 50) |
| GET | /api/admin/products/?status=pending | Staff, Admin | Products to review |
| POST | /api/admin/products/<id>/approve/ | Staff, Admin | Approve (needs at least one image) |
| POST | /api/admin/products/<id>/reject/ | Staff, Admin | Reject, body: `{"reason": "..."}` |

## Cart, wishlist and addresses
- Only **customers** have a cart, wishlist and addresses. Guests who press "Add to cart" or the heart are sent to login and brought back. Sellers, staff and admins do not shop with those accounts.
- The cart stores only the product and quantity. **Prices are always read live**, so a cart can never show an old price. Checkout copies the price into the order, so later price changes never affect it.
- A product can be added only if it is public (approved, visible, seller approved and active) and in stock. You cannot add more than the stock, more than 10 of one item, or more than 30 different products.
- If a product later sells out, is hidden or the seller is blocked, its cart line stays but is flagged ("Out of stock", "Only 2 left in stock", "No longer available") and is left out of the total. The customer can still lower the quantity or remove it.
- Wishlist: only products customers can still see are listed. Up to 200 saved products.
- Addresses: up to 10 per customer, exactly one default (enforced by the database). The first address is the default, deleting the default hands the role to another address. Pincode, mobile number and state are validated.
- Every cart line, wishlist entry and address belongs to one customer. Another customer's id returns 404.

## Orders and checkout
- **Order** = one checkout. It is split into one **package (shipment) per seller**, because each seller confirms, packs and ships on their own. A customer buying from two sellers sees two packages in one order.
- Payment is **Cash on Delivery** only. Allowed up to `COD_MAX_ORDER_VALUE` (50,000 by default). Delivery is `DELIVERY_CHARGE` (40) unless the items total reaches `FREE_DELIVERY_ABOVE` (500). All three can be changed in `.env`.
- Checkout runs in **one database transaction** with the cart and product rows locked. Stock is checked again and reduced at that moment, so two people cannot buy the last item. If anything fails, nothing is saved. A second click finds an empty cart, so no double order.
- The delivery address, product names, images and prices are **copied** into the order. Later edits or deleted addresses or products never change an old order.
- The commission percentage and amounts are **frozen per package** at purchase time (the database checks that commission + seller amount = sale amount). Changing a seller's rate later does not touch old orders.
- Status flow now: Placed, Confirmed (seller), Packed (seller). Shipped, Out for delivery and Delivered come in Step 7.
- Cancelling: the customer or the seller can cancel while Placed or Confirmed. Staff and Admin can also cancel a Packed package. Sellers, Staff and Admin must give a reason. Cancelling puts the stock back, once only.
- If one package of a multi-seller order is cancelled, the delivery charge stays until all packages are cancelled. The customer sees the amount still to pay.
- Customers with orders cannot be deleted (orders are kept as records).
- Privacy: a seller never sees the customer's phone, email or street address. Delivery partners will get what they need in Step 7.

## Delivery and tracking
- Status flow: Placed, Confirmed (seller), Packed (seller), **Shipped** (partner picked up), **Out for delivery**, **Delivered**. Every step is saved as a tracking event, and the customer's order page refreshes itself every 15 seconds while the order is moving.
- **Delivery code (OTP):** when the partner starts the delivery the customer sees a 6 digit code on their order page. The partner must type it to mark the parcel delivered. The code is calculated from the server's secret key and a random value, so it is never stored in plain form and never appears in any partner, seller or admin response. 5 wrong codes lock the parcel, and Staff/Admin can issue a new code from Admin Panel > Orders.
- **Privacy:** the partner sees only cities and pincodes until they take the parcel, then the pickup address, and the customer's name, phone and address only between pickup and delivery. The customer sees the partner's first name and phone only while the parcel is out for delivery. Sellers see only the partner's first name.
- **Cash on delivery:** the partner collects `cod_amount` (the package items plus the order's delivery charge, which is added to one package only, so the customer pays it once). The amount and the partner fee (`DELIVERY_PARTNER_FEE`, 30 by default) are saved on delivery.
- Nobody can cancel a parcel after pickup. Staff and Admin can cancel up to Packed, even if a partner already took it.
- Not in this step: handing the collected cash over to ShopKart, partner payouts, failed delivery and returns. These come with the admin reports step.

## Money: cash, payouts and reports
- **Cash from partners:** a partner collects cash on delivery. `cash in hand = cash collected on delivered parcels - deposits recorded`. When the partner hands cash to ShopKart, Staff or Admin records it under **Partner Cash**. The partner sees their own balance in My Deliveries.
- **Seller payouts:** `balance = seller amount on delivered parcels - payouts recorded`. ShopKart transfers the money from its own bank, then an **Admin** records it under **Seller Payouts** with the bank reference (UTR). ShopKart does not move money by itself. Staff can view but not record payouts. The seller needs PAN and bank details saved first, and sees their balance and payout history under Earnings.
- Balances are always calculated from the records (never stored), and recording a deposit or payout locks that person's row, so two people clicking together cannot record more than is owed. The database also rejects zero or negative amounts.
- **Reports:** daily delivered sales and commission, packages placed, delivered and cancelled, top 5 sellers and products, and how much money is still owed each way. Only delivered parcels count as sales.
- **CSV export** (Admin only) is protected against spreadsheet formula injection: any cell that starts with `=`, `+`, `-` or `@` gets a leading `'`, so a store named `=HYPERLINK(...)` cannot run in Excel.
- Not included: refunds and returns (online payments do not exist yet, only COD), tax invoices and GST reports.

## Reviews and ratings
- **Verified buyers only:** a customer can review a product only after a **delivered** order that contains it (checked on the server). Placed, shipped or cancelled orders do not count. Each customer can write one review per product (the database enforces it), and can edit or delete it later.
- Rating is 1 to 5 stars. Title (100) and comment (1000) are optional. Text is trimmed and invisible control characters are removed. The pages show text as plain text, so HTML or scripts typed into a review cannot run.
- **Privacy:** reviews show a name like "Anup P." and never an email. Only Staff and Admin see who wrote a review.
- **Average rating** is saved on the product and recalculated whenever a review is added, edited, deleted, hidden or shown again, so product lists can show it and sort by it ("Top rated") without extra work. Hidden reviews are not counted.
- **Seller reply:** the seller of the product can answer each review once (and edit or remove the answer). Everyone sees it under the review. Sellers cannot edit or hide reviews.
- **Moderation:** Staff and Admin can hide a review with a reason (abuse, spam, personal details) and show it again, and can remove a seller reply. The customer sees why their review was hidden. Editing a hidden review does not make it visible again.
- Writing, editing, deleting and replying are rate limited (30 per hour per user).
- Not included: review photos, "helpful" votes, and reporting a review (customers cannot flag reviews yet; Staff find them in the Reviews page).

## Seller store and commission
- A seller must complete the **store profile** (store name, support phone, pickup address) before adding products. Bank details are needed later, for payouts.
- Customers see "Sold by <store>" on every product and can open the public store page (`/store/<slug>`). Only the store name, about text, logo, city and state are public. Address, phone, PAN, GST and bank details are private.
- **PAN and bank account numbers are encrypted in the database** and the API only ever returns a masked version (for example `XXXXXXXX9012`), to the seller and to the Admin Panel alike.
- Adding or changing PAN or bank details asks for the seller's password again, and that check is rate limited (10 per minute) so a stolen login cannot be used to guess it.
- Every seller has their own commission rate. New sellers get `COMMISSION_PERCENT` from `.env` (10 by default). Only an Admin can change it, from Users > Store. Each order package stores the commission and the seller's share (they always add up to the exact amount, using `apps/sellers/commission.py`). The seller sees them under Earnings. Bank payouts come in a later step.

## Product rules
- New products start as **pending**. Only **approved + visible** products of **approved sellers** are public.
- Changing name, description, brand or category on an approved product sends it back for review. Price and stock changes do not.
- Selling price can never be higher than MRP.
- Up to 6 images per product, JPEG/PNG/WEBP only, max 5 MB each (checked on the real file content, not the file name).
- Images are stored on Cloudinary. Thumbnails are generated by Cloudinary URL transformations.

## Tests
```bash
cd backend
python manage.py test --settings=config.settings_test
```
252 tests. They use an in-memory database and local file storage, so no PostgreSQL or Cloudinary is needed.

## Security
- All secrets live in `.env` (listed in `.gitignore`)
- Passwords are hashed. Minimum 8 characters, common passwords blocked
- Access token lasts 15 minutes and is kept only in memory (never localStorage)
- Refresh token is an httpOnly cookie, lasts 7 days, is rotated, and the old one is blacklisted. Logout blacklists it too
- Rate limits: login/register 10 per minute, image uploads 30 per minute, anonymous 120 per minute, logged-in users 240 per minute
- Only Customer, Seller and Delivery Partner can self-register. Staff and Admin are created by an Admin. Extra fields such as `is_superuser` or `is_approved` in a request are ignored
- Role, approval status, product status and seller cannot be changed by the client
- A seller can only see and edit their own products and images (others get 404)
- Orders: checkout is rate limited, runs in one locked transaction, and only trusts the server's prices and stock. Customers see only their own orders, sellers only their own packages (others get 404), and sellers never see phone or street address
- Reviews: only customers with a delivered order can review, one per product (database rule), others' reviews return 404, only Staff/Admin can hide, and the public never sees emails
- Money: deposits and payouts lock the row, cannot exceed what is owed, payouts are Admin only, bank numbers stay masked, and the CSV export blocks formula injection
- Delivery: partners can only act on parcels assigned to them, steps must be in order, a parcel can be taken by only one partner (row lock), and the delivery code is checked with a constant-time compare, rate limited and locked after 5 wrong tries
- Cart, wishlist and address APIs are customer-only and scoped to the logged in user. Stock and availability are checked on the server, never trusted from the browser. Cart changes lock the cart row so two quick requests cannot push the quantity past the stock
- PAN and bank account numbers are encrypted at rest (Fernet) with `FIELD_ENCRYPTION_KEY` and returned masked only. Django admin is off, so there is no screen that shows them in full
- Seller and Delivery accounts need approval before they can work. Revoking approval takes effect on the very next request
- Blocking a user blacklists all their refresh tokens, so they are logged out everywhere at once
- Staff cannot see or change Staff/Admin accounts. Nobody can edit an Admin account or their own account through the panel. The panel can only change `is_approved` and `is_active`, never roles or passwords
- Django's built-in admin site is disabled by default (`ENABLE_DJANGO_ADMIN=False`), which removes a common attack target
- Uploaded files are validated with Pillow (real format, size, count limit)
- CORS allows only the frontend URL. With `DEBUG=False`: HTTPS redirect, secure cookies and HSTS turn on automatically
- Frontend role checks only hide pages. The real protection is the backend permission classes

## Uploading to GitHub
1. Create a **private** repository named `shopkart` on https://github.com/new (do not add a README or .gitignore).
2. In the `ShopKart` folder (the one containing `backend` and `frontend`):
```bash
git init
git add .
git status          # STOP if you see .env, venv or node_modules listed
git commit -m "ShopKart: setup, auth and products"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/shopkart.git
git push -u origin main
```
GitHub does not accept your account password. Use a Personal Access Token (GitHub > Settings > Developer settings) or GitHub Desktop.
After each step: `git add . && git commit -m "Step N: ..." && git push`.

## Roadmap
1. Project setup (done)
2. Custom User, roles, JWT login/register (done)
3. Categories, products, Cloudinary images, seller panel, staff review (done)
4. Seller store profile, bank details and commission rate (done). Earnings and payouts come with orders
5. Cart, wishlist, addresses (done)
6. Orders and checkout (COD), seller orders and earnings (done)
7. Delivery partner flow and tracking (done)
8. Admin Panel: users, categories, product review, orders, partner cash, seller payouts and reports (done)
9. Reviews and ratings (done)
10. Deployment
