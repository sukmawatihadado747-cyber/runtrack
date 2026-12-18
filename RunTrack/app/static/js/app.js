document.addEventListener("DOMContentLoaded", () => {
  // Mobile Sidebar Toggle
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const openBtn = document.getElementById("sidebarToggleBtn");

  const closeSidebar = () => {
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("show");
  };

  if (openBtn && sidebar && backdrop) {
    openBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("show");
    });
    backdrop.addEventListener("click", closeSidebar);
  }

  // Auto dismiss flash alerts
  document.querySelectorAll(".alert.auto-dismiss").forEach((alertEl) => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
      bsAlert.close();
    }, 4500);
  });

  // Activity Detail Modal Handler
  const detailModalEl = document.getElementById("activityDetailModal");
  if (detailModalEl) {
    const detailModal = new bootstrap.Modal(detailModalEl);
    document.querySelectorAll(".btn-detail-activity").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.id;
        try {
          const res = await fetch(`/activities/${id}`, {
            headers: { "X-Requested-With": "XMLHttpRequest" },
          });
          if (!res.ok) throw new Error("Gagal memuat detail aktivitas.");
          const data = await res.json();
          document.getElementById("detailNama").textContent = data.nama_aktivitas;
          document.getElementById("detailJenis").textContent = data.jenis_olahraga;
          document.getElementById("detailTanggal").textContent = data.tanggal_display;
          document.getElementById("detailJarak").textContent = `${data.jarak_km} km`;
          document.getElementById("detailDurasi").textContent = `${data.durasi_menit} menit`;
          document.getElementById("detailKecepatan").textContent = `${data.kecepatan_kmj} km/jam`;
          document.getElementById("detailPace").textContent = data.pace_label;
          document.getElementById("detailCatatan").textContent = data.catatan || "-";
          detailModal.show();
        } catch (err) {
          alert(err.message);
        }
      });
    });
  }

  // Activity Edit Modal Handler
  const editActivityModalEl = document.getElementById("editActivityModal");
  if (editActivityModalEl) {
    const editForm = document.getElementById("editActivityForm");
    document.querySelectorAll(".btn-edit-activity").forEach((btn) => {
      btn.addEventListener("click", () => {
        editForm.action = `/activities/${btn.dataset.id}/edit`;
        document.getElementById("editNamaAktivitas").value = btn.dataset.nama || "";
        document.getElementById("editJenisOlahraga").value = btn.dataset.jenis || "Lari";
        document.getElementById("editTanggal").value = btn.dataset.tanggal || "";
        document.getElementById("editJarakKm").value = btn.dataset.jarak || "";
        document.getElementById("editDurasiMenit").value = btn.dataset.durasi || "";
        document.getElementById("editCatatan").value = btn.dataset.catatan || "";
      });
    });
  }

  // Activity Delete Modal Handler
  const deleteActivityModalEl = document.getElementById("deleteActivityModal");
  if (deleteActivityModalEl) {
    const deleteForm = document.getElementById("deleteActivityForm");
    const deleteNameEl = document.getElementById("deleteActivityName");
    document.querySelectorAll(".btn-delete-activity").forEach((btn) => {
      btn.addEventListener("click", () => {
        deleteForm.action = `/activities/${btn.dataset.id}/delete`;
        deleteNameEl.textContent = btn.dataset.nama || "aktivitas ini";
      });
    });
  }

  // Goal Edit Modal Handler
  const editGoalModalEl = document.getElementById("editGoalModal");
  if (editGoalModalEl) {
    const editGoalForm = document.getElementById("editGoalForm");
    document.querySelectorAll(".btn-edit-goal").forEach((btn) => {
      btn.addEventListener("click", () => {
        editGoalForm.action = `/goals/${btn.dataset.id}/edit`;
        document.getElementById("editGoalJudul").value = btn.dataset.judul || "";
        document.getElementById("editGoalPeriode").value = btn.dataset.periode || "Mingguan";
        document.getElementById("editGoalTipe").value = btn.dataset.tipe || "Jarak";
        document.getElementById("editGoalJenis").value = btn.dataset.jenis || "Semua";
        document.getElementById("editGoalNilai").value = btn.dataset.nilai || "";
      });
    });
  }

  // Goal Delete Modal Handler
  const deleteGoalModalEl = document.getElementById("deleteGoalModal");
  if (deleteGoalModalEl) {
    const deleteGoalForm = document.getElementById("deleteGoalForm");
    const deleteGoalName = document.getElementById("deleteGoalName");
    document.querySelectorAll(".btn-delete-goal").forEach((btn) => {
      btn.addEventListener("click", () => {
        deleteGoalForm.action = `/goals/${btn.dataset.id}/delete`;
        deleteGoalName.textContent = btn.dataset.judul || "target ini";
      });
    });
  }

  // Dynamic unit label hint on Goal forms
  const bindGoalUnitHint = (selectId, hintId) => {
    const sel = document.getElementById(selectId);
    const hint = document.getElementById(hintId);
    if (!sel || !hint) return;
    const update = () => {
      const val = sel.value;
      if (val === "Jarak") hint.textContent = "Satuan: Kilometer (km)";
      else if (val === "Durasi") hint.textContent = "Satuan: Menit";
      else hint.textContent = "Satuan: Jumlah Aktivitas (kali)";
    };
    sel.addEventListener("change", update);
    update();
  };
  bindGoalUnitHint("addGoalTipe", "addGoalUnitHint");
  bindGoalUnitHint("editGoalTipe", "editGoalUnitHint");
});
