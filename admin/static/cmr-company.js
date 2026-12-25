const fill = document.getElementById('cmr-fill-company');
const rolePicker = document.getElementById('cmr-mark-role');
const applyMark = document.getElementById('cmr-apply-mark');
const roleStatus = document.getElementById('cmr-role-status');
const fillStatus = document.getElementById('cmr-fill-status');
const fillBottom = document.getElementById('cmr-fill-company-bottom');
const normalize = value => value.trim().replace(/\s+/g, ' ');
function fillCompany(role) {
  if (!['sender', 'carrier', 'consignee'].includes(role)) return false;
  const box = document.querySelector('textarea[name="'+role+'"]');
  const company = document.querySelector('.cmr-company-fill').dataset.company;
  if (!box || !company.trim()) return false;
  if (box.value.trim() && normalize(box.value) !== normalize(company) &&
      !window.confirm('Seçili tarafta mevcut bilgi var. Bu taraf gerçekten şirketiniz mi? Şirket bilgilerinizle değiştirilsin mi?')) return false;
  box.value = company;
  box.dispatchEvent(new Event("input", {bubbles:true}));
  fillStatus.textContent = 'Bilgiler aktarıldı. Tarafı doğrulayıp Taslağı kaydet düğmesine basın.';
  box.focus();
  if (applyMark) {
    applyMark.disabled = true;
    roleStatus.textContent = 'Bilgiler aktarıldı. Önce belgeyi kaydedin; sonra görseli ekleyin.';
  }
  return true;
}
let edited = false;
if (fill) fill.addEventListener('click', () => {
  if (fillCompany(document.getElementById('cmr-company-role').value)) edited = true;
});
if (rolePicker) {
  const update = () => {
    const selected = rolePicker.selectedOptions[0];
    const matches = selected && selected.dataset.match === 'yes';
    applyMark.disabled = edited || !matches;
    fillBottom.disabled = !rolePicker.value;
    roleStatus.textContent = edited ? 'Önce belgeyi kaydedin; sonra görseli ekleyin.' :
      !rolePicker.value ? 'Şirketinizin gerçek rolünü seçin.' :
      matches ? 'Kayıtlı şirket bilgileri eşleşiyor. Belgeyi doğrulayarak görseli ekleyebilirsiniz.' :
      'Bu taraf kayıtlı şirketle eşleşmiyor. Gerçek rolünüz buysa şirket bilgilerinizi aktarın ve belgeyi kaydedin.';
  };
  rolePicker.addEventListener('change', update);
  fillBottom.addEventListener('click', () => {
    if (fillCompany(rolePicker.value)) edited = true;
  });
  document.querySelectorAll('form[action="/admin/logistics/cmr"] textarea').forEach(box => {
    box.addEventListener('input', () => { edited = true; update(); });
  });
  update();
}

const fillSender=document.getElementById('cmr-fill-sender');
const applySender=document.getElementById('cmr-apply-sender');
function invalidateSender(){
  if (applySender) {
    applySender.disabled=true;
    document.getElementById('cmr-sender-mark-status').textContent='Belge değişti. Önce kaydedip göndericinin onayını doğrulayın.';
  }
}
document.querySelectorAll('form[action="/admin/logistics/cmr"] textarea').forEach(box=>box.addEventListener('input',invalidateSender));
if (fillSender) fillSender.addEventListener('click',()=>{
  const box=document.querySelector('textarea[name="sender"]');
  const value=fillSender.dataset.sender;
  if (!box || !value.trim()) return;
  if (box.value.trim() && normalize(box.value)!==normalize(value) && !window.confirm('Bu belgenin gerçek göndericisi kayıtlı firma mı? Mevcut bilgiyi değiştirilsin mi?')) return;
  box.value=value;
  box.dispatchEvent(new Event('input',{bubbles:true}));
  document.getElementById('cmr-sender-fill-status').textContent='Gönderici bilgileri aktarıldı. Belgeyi kontrol edip kaydedin.';
  box.focus();
});
