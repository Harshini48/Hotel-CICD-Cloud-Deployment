(() => {
    const menuButton = document.querySelector(".menu-toggle");
    const navigation = document.querySelector("#primary-navigation");

    if (menuButton && navigation) {
        const closeMenu = () => {
            menuButton.setAttribute("aria-expanded", "false");
            menuButton.setAttribute("aria-label", "Open navigation");
            navigation.classList.remove("is-open");
        };

        menuButton.addEventListener("click", () => {
            const isOpen = menuButton.getAttribute("aria-expanded") === "true";
            menuButton.setAttribute("aria-expanded", String(!isOpen));
            menuButton.setAttribute("aria-label", isOpen ? "Open navigation" : "Close navigation");
            navigation.classList.toggle("is-open", !isOpen);
        });

        navigation.addEventListener("click", (event) => {
            if (event.target instanceof HTMLAnchorElement) closeMenu();
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape") closeMenu();
        });
    }

    const localDate = (date) => {
        const timezoneOffset = date.getTimezoneOffset() * 60_000;
        return new Date(date.getTime() - timezoneOffset).toISOString().slice(0, 10);
    };
    const today = localDate(new Date());

    document.querySelectorAll('input[type="date"]').forEach((input) => {
        input.min = today;
    });

    const checkIn = document.querySelector("#check-in");
    const checkOut = document.querySelector("#check-out");
    if (checkIn && checkOut) {
        const updateCheckoutMinimum = () => {
            const nextDay = new Date(`${checkIn.value || today}T00:00:00`);
            nextDay.setDate(nextDay.getDate() + 1);
            checkOut.min = localDate(nextDay);
        };
        checkIn.addEventListener("change", updateCheckoutMinimum);
        updateCheckoutMinimum();
    }

    document.querySelectorAll(".booking-form, .availability-form").forEach((form) => {
        form.addEventListener("submit", (event) => {
            const start = form.querySelector('[name="check_in"]');
            const end = form.querySelector('[name="check_out"]');

            if (start && end) {
                end.setCustomValidity(
                    start.value && end.value && end.value <= start.value
                        ? "Check-out must be after check-in."
                        : ""
                );
            }

            if (!form.checkValidity()) {
                event.preventDefault();
                form.reportValidity();
            }
        });
    });
})();
