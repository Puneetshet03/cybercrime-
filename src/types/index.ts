
export type RiskLevel = 'Low' | 'Moderate' | 'High' | 'Critical';
export interface Metric { label:string; value:number|string; change?:number; icon?:string; }
export interface DashboardResponse {
  dataset_info?:{ id?:number; name:string; source_type:string; is_synthetic?:boolean; row_count:number; date_frequency:string; min_date?:string; max_date?:string; };
  total_cases:number; forecasted_cases:number; growth_percent:number; high_risk_states:string[];
  top_category:string; overall_risk:RiskLevel; monthly_trend:{month:string; actual?:number; predicted?:number}[];
  yearly_stats:{year:string; cases:number}[]; category_distribution:{category:string; cases:number}[];
  state_comparison:{state:string; cases:number; risk:RiskLevel}[]; insights:string[];
}
export interface ForecastRequest { state:string; category:string; months:number; }
export interface ForecastResponse { state:string; category:string; horizon_months:number; predicted_cases:number; risk_score:number; risk_level:RiskLevel; explanation:string; confidence_interval?:{lower:number;upper:number}; trend:{period:string; actual?:number; predicted:number}[]; }
export interface ApiError { message:string; detail?:string; }
