# SmartGym X4 — Modern Fitness Booking & Trainer Platform

SmartGym X4 is an advanced, web-based fitness management platform designed to connect clients with certified personal trainers and private micro-gyms across major Arab cities. The system enables users to book one-on-one training sessions, reserve micro-gym spaces, purchase session packages, top-up a secure digital wallet, and track their full training progress through a unified dashboard.

---

🚀 Core Features & Requirements

👥 User Types
- Client – books sessions and gyms  
- Coach – certified trainer or micro-gym owner (requires admin approval)  
- Admin – full platform management  

---

🔐 1. Authentication & User Management
- Combined Login / Registration interface  
- Role-based accounts: Client (default), Coach (approval), Admin  
- Profile setup wizard for coaches (bio, pricing, schedule)  
- Email verification & password reset  
- Secure session & CSRF protection  

---

🏋️ 2. Gym System (Core Booking Engine)
- Book 1-on-1 private training sessions  
- Reserve micro-gym spaces by the hour  
- Real-time availability calendar (Calendly-style)  
- Session packages (8 sessions, 12 sessions, etc.)  
- Monthly unlimited membership plans  
- Instant or request-based booking  
- Rescheduling & cancellations (24-hour policy)  

---

⭐ 3. Review & Rating System
- Only clients with completed sessions can review  
- 1–5 star rating + written feedback  
- Coaches can reply to reviews  
- Average rating displayed on profile & search results  

---

🎨 4. UI / UX
- Fully responsive UI (Bootstrap 5)  
- Advanced coach filters: price, rating, availability  
- One-click booking flow  
- Wallet balance always visible  
- Color-coded session types  

---

🛠️ 5. Admin Dashboard
- Approve / Reject coaches  
- Manage bookings & transactions  
- Revenue reports overview  
- Manage specializations & featured coaches  
- User management tools  
- Announcement banner system  

---

🔒 6. Platform Security
- Strong password hashing  
- CSRF protection on all forms  
- Input validation  
- Safe file uploads  
- SQL injection protection  

---

📌 Tech Stack (Proposed)
- Backend: Django / Django REST Framework  
- Frontend: Bootstrap 5 + JS  
- Database: PostgreSQL  
- Auth: Django Auth  
- Deployment: AWS  

---

📎 Project Status
🚧 Development in progress
