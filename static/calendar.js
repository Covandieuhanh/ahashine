(function () {
  const STATUS_CLASS = {
    accepted: "approved",
    completed: "completed",
    "no-show": "no-show",
    cancelled: "cancelled",
    pending: "pending",
    rejected: "rejected",
  };

  function createElement(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (typeof text === "string") el.textContent = text;
    return el;
  }

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function formatIsoDate(date) {
    return [
      date.getFullYear(),
      pad(date.getMonth() + 1),
      pad(date.getDate()),
    ].join("-");
  }

  function parseIsoDate(dateText) {
    const parts = String(dateText || "").split("-").map(Number);
    if (parts.length !== 3 || parts.some(Number.isNaN)) {
      return new Date();
    }
    return new Date(parts[0], parts[1] - 1, parts[2], 12, 0, 0, 0);
  }

  function monthTitle(date) {
    return "Tháng " + (date.getMonth() + 1) + ", " + date.getFullYear();
  }

  function agendaTitle(date) {
    return new Intl.DateTimeFormat("vi-VN", {
      weekday: "long",
      day: "numeric",
      month: "numeric",
      year: "numeric",
    }).format(date);
  }

  function startOfWeek(date) {
    const copy = new Date(date.getFullYear(), date.getMonth(), date.getDate(), 12, 0, 0, 0);
    const shift = (copy.getDay() + 6) % 7;
    copy.setDate(copy.getDate() - shift);
    return copy;
  }

  function firstOfMonth(date) {
    return new Date(date.getFullYear(), date.getMonth(), 1, 12, 0, 0, 0);
  }

  function shiftMonth(date, delta) {
    return new Date(date.getFullYear(), date.getMonth() + delta, 1, 12, 0, 0, 0);
  }

  function monthKey(date) {
    return formatIsoDate(date).slice(0, 7);
  }

  function compareEvents(left, right) {
    if (left.start_at !== right.start_at) {
      return left.start_at.localeCompare(right.start_at);
    }
    return String(left.title || "").localeCompare(String(right.title || ""));
  }

  function normalizeEvent(item) {
    const normalizedStatus = item.status === "approved" ? "accepted" : item.status;
    return {
      id: item.id,
      title: item.title || item.service_name || "Lịch hẹn",
      meta: item.meta || "",
      status: normalizedStatus || "accepted",
      status_label: item.status_label || normalizedStatus || "",
      service_name: item.service_name || "",
      start_at: item.start_at || "",
      end_at: item.end_at || "",
      time_label: item.time_label || "",
      day: String(item.start_at || "").slice(0, 10),
      status_actions: Array.isArray(item.status_actions) ? item.status_actions.slice() : [],
      action_path: item.action_path || "",
      return_to: item.return_to || "",
      staff_label: item.staff_label || "",
      assigned_staff_id: item.assigned_staff_id || "",
      assign_enabled: Boolean(item.assign_enabled),
      assign_path: item.assign_path || "",
    };
  }

  function buildEvents(rawEvents) {
    return (rawEvents || []).map(normalizeEvent).sort(compareEvents);
  }

  function init(options) {
    const root = document.getElementById(options.rootId);
    const dataEl = document.getElementById(options.dataId);
    if (!root || !dataEl) return;

    const monthTitleEl = root.querySelector("[data-role='month-title']");
    const monthGridEl = root.querySelector("[data-role='month-grid']");
    const agendaTitleEl = root.querySelector("[data-role='agenda-title']");
    const agendaListEl = root.querySelector("[data-role='agenda-list']");
    const feedbackEl = root.querySelector("[data-role='feedback']");
    const staffOptions = Array.isArray(options.staffOptions) ? options.staffOptions : [];

    const events = buildEvents(JSON.parse(dataEl.textContent || "[]"));
    const todayIso = formatIsoDate(new Date());
    const initialDay = events.find((item) => item.day >= todayIso)?.day || events[0]?.day || todayIso;
    const state = {
      selectedDay: initialDay,
      visibleMonth: firstOfMonth(parseIsoDate(initialDay)),
    };
    let feedbackTimer = null;

    function eventsForDay(day) {
      return events.filter((item) => item.day === day);
    }

    function eventsForVisibleMonth() {
      const visibleKey = monthKey(state.visibleMonth);
      return events.filter((item) => item.day.slice(0, 7) === visibleKey);
    }

    function defaultDayForMonth(date) {
      const visibleKey = monthKey(date);
      const nextEvent = events.find((item) => item.day.slice(0, 7) === visibleKey);
      return nextEvent ? nextEvent.day : formatIsoDate(firstOfMonth(date));
    }

    function selectDay(day, syncMonth) {
      state.selectedDay = day;
      if (syncMonth) {
        state.visibleMonth = firstOfMonth(parseIsoDate(day));
      }
      render();
    }

    function showFeedback(message, tone) {
      if (!feedbackEl || !message) return;
      feedbackEl.hidden = false;
      feedbackEl.textContent = message;
      feedbackEl.className = "booking-calendar-feedback booking-calendar-feedback--" + (tone || "success");
      window.clearTimeout(feedbackTimer);
      feedbackTimer = window.setTimeout(function () {
        feedbackEl.hidden = true;
      }, 2600);
    }

    function replaceEvent(nextItem) {
      const nextEvent = normalizeEvent(nextItem || {});
      const index = events.findIndex(function (item) {
        return String(item.id || "") === String(nextEvent.id || "");
      });
      if (index >= 0) {
        events[index] = nextEvent;
      } else {
        events.push(nextEvent);
      }
      events.sort(compareEvents);
    }

    function setFormBusy(form, isBusy) {
      form.classList.toggle("is-busy", isBusy);
      Array.from(form.elements || []).forEach(function (field) {
        field.disabled = isBusy;
      });
    }

    async function submitAgendaForm(form) {
      setFormBusy(form, true);
      try {
        const payload = new URLSearchParams(new FormData(form));
        const response = await fetch(form.action, {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest",
          },
          credentials: "same-origin",
          body: payload.toString(),
        });
        const data = await response.json().catch(function () {
          return null;
        });
        if (!response.ok || !data || !data.ok) {
          throw new Error((data && data.message) || "Không thể cập nhật booking lúc này.");
        }
        if (data.event) {
          replaceEvent(data.event);
          render();
        }
        showFeedback(data.message || "Đã cập nhật booking.", "success");
      } catch (error) {
        showFeedback(error.message || "Không thể cập nhật booking lúc này.", "error");
      } finally {
        setFormBusy(form, false);
      }
    }

    function renderAgenda() {
      const currentDate = parseIsoDate(state.selectedDay);
      const dayEvents = eventsForDay(state.selectedDay);
      agendaTitleEl.textContent = agendaTitle(currentDate);
      agendaListEl.innerHTML = "";
      if (!dayEvents.length) {
        const emptyItem = createElement("li", "agenda-empty", options.emptyDayMessage || "");
        agendaListEl.appendChild(emptyItem);
        return;
      }
      dayEvents.forEach((item) => {
        const tone = STATUS_CLASS[item.status] || "approved";
        const row = createElement("li", "agenda-item agenda-item--" + tone);
        const top = createElement("div", "agenda-top");
        const time = createElement("strong", "agenda-time", item.time_label || "--:--");
        const status = createElement("span", "agenda-status agenda-status--" + tone, item.status_label || item.status);
        const title = createElement("div", "agenda-event-title", item.title);
        const meta = createElement("div", "agenda-meta", item.meta);
        top.appendChild(time);
        top.appendChild(status);
        row.appendChild(top);
        row.appendChild(title);
        if (item.meta) {
          row.appendChild(meta);
        }
        const assigneeWrap = createElement("div", "agenda-assignee");
        const assigneeLabel = createElement("span", "agenda-assignee-label", "Nhân viên");
        assigneeWrap.appendChild(assigneeLabel);
        if (item.assign_enabled && item.assign_path && staffOptions.length) {
          const trigger = createElement("button", "agenda-assignee-trigger", item.staff_label || "Chưa gán nhân viên");
          trigger.type = "button";
          trigger.setAttribute("aria-expanded", "false");

          const form = createElement("form", "agenda-assignee-form");
          form.method = "POST";
          form.action = item.assign_path;
          form.hidden = true;

          const idInput = createElement("input");
          idInput.type = "hidden";
          idInput.name = "id";
          idInput.value = String(item.id || "");

          const returnInput = createElement("input");
          returnInput.type = "hidden";
          returnInput.name = "return_to";
          returnInput.value = String(item.return_to || "");

          const select = createElement("select", "agenda-assignee-select");
          select.name = "staff_id";
          staffOptions.forEach((staff) => {
            const option = createElement("option", "", staff.label || "");
            option.value = String(staff.id || "");
            option.selected = String(staff.id || "") === String(item.assigned_staff_id || "");
            select.appendChild(option);
          });

          const button = createElement("button", "btn ghost small", "Cập nhật nhân viên");
          button.type = "submit";

          form.appendChild(idInput);
          form.appendChild(returnInput);
          form.appendChild(select);
          form.appendChild(button);
          trigger.addEventListener("click", function () {
            const isOpening = form.hidden;
            form.hidden = !form.hidden;
            trigger.setAttribute("aria-expanded", isOpening ? "true" : "false");
          });
          assigneeWrap.appendChild(trigger);
          assigneeWrap.appendChild(form);
        } else {
          assigneeWrap.appendChild(createElement("span", "agenda-assignee-static", item.staff_label || "Chưa gán nhân viên"));
        }
        row.appendChild(assigneeWrap);
        if (Array.isArray(item.status_actions) && item.status_actions.length && item.action_path) {
          const actions = createElement("div", "agenda-actions");
          item.status_actions.forEach((action) => {
            const form = createElement("form", "agenda-action-form");
            form.method = "POST";
            form.action = item.action_path;

            const idInput = createElement("input");
            idInput.type = "hidden";
            idInput.name = "id";
            idInput.value = String(item.id || "");

            const statusInput = createElement("input");
            statusInput.type = "hidden";
            statusInput.name = "status";
            statusInput.value = String(action.value || "");

            const returnInput = createElement("input");
            returnInput.type = "hidden";
            returnInput.name = "return_to";
            returnInput.value = String(item.return_to || "");

            const button = createElement("button", "btn ghost small", action.label || action.value || "");
            button.type = "submit";

            form.appendChild(idInput);
            form.appendChild(statusInput);
            form.appendChild(returnInput);
            form.appendChild(button);
            actions.appendChild(form);
          });
          row.appendChild(actions);
        }
        agendaListEl.appendChild(row);
      });
    }

    function renderMonthGrid() {
      monthTitleEl.textContent = monthTitle(state.visibleMonth);
      monthGridEl.innerHTML = "";
      const start = startOfWeek(firstOfMonth(state.visibleMonth));
      for (let index = 0; index < 42; index += 1) {
        const cellDate = new Date(start.getFullYear(), start.getMonth(), start.getDate() + index, 12, 0, 0, 0);
        const iso = formatIsoDate(cellDate);
        const dayEvents = eventsForDay(iso);
        const cell = createElement("button", "month-cell");
        cell.type = "button";
        if (cellDate.getMonth() !== state.visibleMonth.getMonth()) {
          cell.classList.add("is-outside");
        }
        if (iso === todayIso) {
          cell.classList.add("is-today");
        }
        if (iso === state.selectedDay) {
          cell.classList.add("is-selected");
        }
        if (dayEvents.length) {
          cell.classList.add("has-events");
        }

        const head = createElement("div", "month-day-head");
        const dayLabel = cellDate.getDate() === 1 || cellDate.getMonth() !== state.visibleMonth.getMonth()
          ? cellDate.getDate() + "/" + (cellDate.getMonth() + 1)
          : String(cellDate.getDate());
        const number = createElement("span", "month-day-number", dayLabel);
        const total = createElement("span", "month-day-total", dayEvents.length ? dayEvents.length + " lịch" : "");
        if (dayEvents.length) {
          total.textContent = dayEvents.length + " lịch";
        }
        head.appendChild(number);
        head.appendChild(total);
        cell.appendChild(head);

        const markers = createElement("div", "month-markers");
        const grouped = {};
        dayEvents.forEach((item) => {
          grouped[item.status] = (grouped[item.status] || 0) + 1;
        });
        Object.keys(grouped).slice(0, 4).forEach((status) => {
          const tone = STATUS_CLASS[status] || "approved";
          const marker = createElement("span", "month-marker month-marker--" + tone, String(grouped[status]));
          markers.appendChild(marker);
        });
        cell.appendChild(markers);
        cell.addEventListener("click", function () {
          selectDay(iso, cellDate.getMonth() !== state.visibleMonth.getMonth());
        });
        monthGridEl.appendChild(cell);
      }
    }

    function render() {
      renderMonthGrid();
      renderAgenda();
    }

    root.querySelectorAll("[data-action='prev-month']").forEach((button) => {
      button.addEventListener("click", function () {
        state.visibleMonth = shiftMonth(state.visibleMonth, -1);
        state.selectedDay = defaultDayForMonth(state.visibleMonth);
        render();
      });
    });

    root.querySelectorAll("[data-action='next-month']").forEach((button) => {
      button.addEventListener("click", function () {
        state.visibleMonth = shiftMonth(state.visibleMonth, 1);
        state.selectedDay = defaultDayForMonth(state.visibleMonth);
        render();
      });
    });

    root.querySelectorAll("[data-action='today']").forEach((button) => {
      button.addEventListener("click", function () {
        state.selectedDay = todayIso;
        state.visibleMonth = firstOfMonth(parseIsoDate(todayIso));
        render();
      });
    });

    root.addEventListener("submit", function (event) {
      const form = event.target;
      if (!(form instanceof HTMLFormElement)) return;
      if (!form.matches(".agenda-action-form, .agenda-assignee-form")) return;
      event.preventDefault();
      submitAgendaForm(form);
    });

    render();
    window.addEventListener("resize", renderMonthGrid);
  }

  window.AhaBookingCalendar = { init: init };
})();
