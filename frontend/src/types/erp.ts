export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_at: string;
  user_id: string;
  organization_id: string;
  company_id: string | null;
  roles: string[];
  permissions: string[];
}

export interface UserProfile {
  id: string;
  organization_id: string;
  company_id: string | null;
  default_branch_id: string | null;
  email: string;
  username: string;
  full_name: string;
  is_active: boolean;
  is_super_admin: boolean;
  roles: string[];
}

export interface Company {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  legal_name: string;
  base_currency: string;
  country_code: string;
  timezone: string;
  city: string;
  is_active: boolean;
  is_sample_data: boolean;
}

export interface Branch {
  id: string;
  company_id: string;
  code: string;
  name: string;
  branch_type: string;
  city: string;
  country_code: string;
  is_headquarters: boolean;
  is_active: boolean;
}

export interface Employee {
  id: string;
  employee_code: string;
  first_name: string;
  last_name: string;
  work_email: string;
  employment_type: string;
  status: string;
  hire_date: string;
  hourly_cost_rate: string;
  skills_json: string[];
  is_sample_data: boolean;
}

export interface Account {
  id: string;
  code: string;
  name: string;
  account_type: "ASSET" | "LIABILITY" | "EQUITY" | "REVENUE" | "EXPENSE";
  sub_type: string;
  currency: string;
  normal_balance: string;
  is_postable: boolean;
}

export interface JournalEntry {
  id: string;
  entry_number: string;
  posting_date: string;
  source_module: string;
  reference: string;
  description: string;
  currency: string;
  status: string;
  lines: Array<{
    id: string;
    account_id: string;
    line_number: number;
    description: string;
    debit: string;
    credit: string;
  }>;
}

export interface FinancialInvoice {
  id: string;
  invoice_type: "PAYABLE" | "RECEIVABLE";
  invoice_number: string;
  counterparty_name: string;
  issue_date: string;
  due_date: string;
  currency: string;
  total_amount: string;
  paid_amount: string;
  status: string;
}

export interface InventoryItem {
  id: string;
  sku: string;
  barcode: string | null;
  name: string;
  item_type: string;
  uom: string;
  reorder_level: string;
  reorder_quantity: string;
  standard_cost: string;
  default_sale_price: string;
  is_active: boolean;
}

export interface PurchaseOrder {
  id: string;
  po_number: string;
  vendor_id: string;
  order_date: string;
  expected_delivery_date: string;
  currency: string;
  total_amount: string;
  status: string;
}

export interface SalesOrder {
  id: string;
  order_number: string;
  customer_id: string;
  order_date: string;
  requested_delivery_date: string;
  currency: string;
  total_amount: string;
  status: string;
}

export interface WorkOrder {
  id: string;
  wo_number: string;
  planned_quantity: string;
  produced_quantity: string;
  scrap_quantity: string;
  status: string;
  actual_material_cost: string;
  actual_overhead_cost: string;
}

export interface SupportTicket {
  id: string;
  ticket_number: string;
  ticket_type: string;
  priority: string;
  subject: string;
  status: string;
  escalation_level: number;
  sla_due_at: string | null;
  csat_score: number | null;
}

export interface WorkflowDefinition {
  id: string;
  code: string;
  name: string;
  module: string;
  trigger_type: string;
  trigger_event: string;
  steps_json: Array<{ step_order: number; step_name: string; assigned_role: string }>;
  visual_graph_json: Record<string, unknown>;
  is_active: boolean;
}
