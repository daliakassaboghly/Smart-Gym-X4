        const sidebar = document.getElementById('sidebar');
        const toggleBtn = document.getElementById('sidebarToggle');

        toggleBtn.addEventListener('click', () => {
            sidebar.classList.toggle('active');
        });

        document.addEventListener('click', (e) => {
            if (window.innerWidth < 992) {
                if (!sidebar.contains(e.target) && !toggleBtn.contains(e.target) && sidebar.classList.contains('active')) {
                    sidebar.classList.remove('active');
                }
            }
        });

        function showSection(sectionId, linkElement) {
            document.querySelectorAll('.content-section').forEach(el => el.classList.remove('active'));
            document.getElementById('section-' + sectionId).classList.add('active');

            document.querySelectorAll('.sidebar-nav .nav-link').forEach(el => el.classList.remove('active'));
            linkElement.classList.add('active');

            const titles = {
                'dashboard': 'Admin Overview',
                'coaches': 'Manage Coaches',
                'clients': 'Manage Clients'
            };
            document.getElementById('page-title').innerText = titles[sectionId];
        }

        
$(document).ready(function () {
    function updateNavbar(user) {
        const authSection = $('.navbar .ms-lg-3').first();
        if (!authSection.length) return;

        const fullName = user?.full_name || 'User';

        authSection.html(`
            <div class="dropdown">
                <button class="btn btn-outline-info dropdown-toggle" type="button" data-bs-toggle="dropdown">
                    <i class="bi bi-person-circle me-2"></i>
                </button>
                <ul class="dropdown-menu dropdown-menu-end shadow">
                    <li>
                        <a class="dropdown-item d-flex align-items-center py-2" href="/profile/">
                            <i class="bi bi-person-circle me-3 text-primary"></i>
                            <div>
                                <div class="fw-semibold">My Profile</div>
                                <small class="text-muted">${fullName}</small>
                            </div>
                        </a>
                    </li>
                    <li><hr class="dropdown-divider my-2"></li>
                    <li>
                        <a class="dropdown-item d-flex align-items-center py-2 text-danger" href="/logout/">
                            <i class="bi bi-box-arrow-right me-3"></i>
                            Logout
                        </a>
                    </li>
                </ul>
            </div>
        `);
    }

    $(document).on('submit', '#login-form', function (e) {
        e.preventDefault();
        $.ajax({
            url: '/login/',
            type: 'POST',
            data: $(this).serialize() + '&action=login',
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            success: function (response) {
                if (response.success) {
                    Swal.fire({
                        icon: 'success',
                        title: 'Welcome back!',
                        text: response.message,
                        timer: 1500,
                        showConfirmButton: false
                    }).then(() => {
                        updateNavbar(response.user);
                        window.location.href = '/';
                    });
                } else {
                    Swal.fire('Error', response.message || 'Invalid credentials', 'error');
                }
            },
            error: function () {
                Swal.fire('Error', 'Something went wrong. Please try again.', 'error');
            }
        });
    });

    $(document).on('submit', '#register-form', function (e) {
        e.preventDefault();
        $.ajax({
            url: '/login/',
            type: 'POST',
            data: $(this).serialize() + '&action=register',
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            success: function (response) {
                if (response.success) {
                    Swal.fire({
                        icon: 'success',
                        title: 'Account Created!',
                        text: response.message,
                        timer: 1500,
                        showConfirmButton: false
                    }).then(() => {
                        updateNavbar(response.user);
                        window.location.href = '/';
                    });
                } else {
                    const errors = Array.isArray(response.errors) 
                        ? response.errors.join('<br>') 
                        : 'Please check your information';
                    Swal.fire('Error', errors, 'error');
                }
            },
            error: function () {
                Swal.fire('Error', 'Registration failed. Please try again.', 'error');
            }
        });
    });
});