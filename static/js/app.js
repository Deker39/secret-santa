function copyField(id) {
  const field = document.getElementById(id);
  field.select();
  field.setSelectionRange(0, 99999);
  navigator.clipboard.writeText(field.value);
}
