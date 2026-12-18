// Keep basket contents out of HTTP access logs and remove the fragment after use.
const products = new URLSearchParams(location.hash.slice(1)).get("products");
if (products !== null) {
  history.replaceState(null, "", location.pathname + location.search);
  const field = document.querySelector('textarea[name="products"]');
  if (products.length <= field.maxLength) field.value = products;
  else {
    field.setCustomValidity(({tr:"Ürün listesi en fazla 3000 karakter olabilir.",en:"Maximum 3000 characters.",ar:"الحد الأقصى 3000 حرف.",fa:"حداکثر ۳۰۰۰ نویسه."})[document.documentElement.lang]);
    field.addEventListener("input", () => field.setCustomValidity(""), {once:true});
    field.reportValidity();
  }
}
