const fill = document.getElementById('cmr-fill-company');
if (fill) fill.addEventListener('click', () => {
  const role = document.getElementById('cmr-company-role').value;
  const box = document.querySelector('textarea[name="'+role+'"]');
  if (box) {
    const company = document.querySelector('.cmr-company-fill').dataset.company;
    if (!box.value.trim() || box.value === company || window.confirm('Seçili alanda mevcut bilgi var. Şirket bilgilerinizle değiştirilsin mi?')) box.value = company;
  }
});
