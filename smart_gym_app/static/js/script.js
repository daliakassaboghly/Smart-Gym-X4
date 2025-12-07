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
