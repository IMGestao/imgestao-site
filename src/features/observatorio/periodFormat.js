export const monthNames=["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"];
export function formatMonth(value){
  const [year,month]=value.split("-");
  return monthNames[Number(month)-1]+"/"+year;
}
