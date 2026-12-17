import AcademicDashboard from "./AcademicDashboard";
import MarketDashboard from "./MarketDashboard";
import StrategicDashboard from "./StrategicDashboard";
import ObservatorioFrame from "./ObservatorioFrame";
import {useSyncExternalStore} from "react";
import {Navigate,useSearchParams} from "react-router-dom";
import "./observatorio.css";
const subscribe=()=>()=>{};
const clientReady=()=>true;
const serverReady=()=>false;
export default function ObservatorioPage({strategic=false}){
  const [params]=useSearchParams();
  const hydrated=useSyncExternalStore(subscribe,clientReady,serverReady);
  const mode=hydrated?params.get("dados"):null;
  if(!strategic&&mode==="instituicoes")return <Navigate replace to="/observatorio/"/>;
  if(!strategic&&mode==="piloto"){
    const axis=params.get("eixo");
    return <Navigate replace to={"/observatorio/temas/"+(axis?"?"+new URLSearchParams({eixo:axis}):"")}/>;
  }
  const market=!strategic&&mode==="mercado";
  return <ObservatorioFrame strategic={strategic} market={market}>{strategic?<StrategicDashboard/>:market?<MarketDashboard/>:<AcademicDashboard/>}</ObservatorioFrame>;
}
