export interface Product {
  id: string;
  product_code: string;
  name: string;
  category: string;
  description?: string;
  image_path?: string | null;
  status: string;
  selling_price: number;
  material_cost: number;
  labour_cost: number;
  packaging_cost: number;
  other_direct_cost: number;
  version: number;
  expected_profit: number;
  profit_margin: number;
}

export interface Material {
  id: string;
  material_code: string;
  name: string;
  category: string;
  unit: string;
  opening_stock: number;
  minimum_stock_level: number;
  default_purchase_price: number;
  available_stock: number;
}

export interface ProductionTask {
  id: string;
  task_number: string;
  task_name: string;
  product_id: string | null;
  product_name: string | null;
  product_category: string | null;
  required_quantity: number;
  completed_quantity: number;
  status: string;
  priority: string;
  start_date: string | null;
  deadline?: string;
  notes?: string;
  version: number;
  remaining_quantity: number;
  progress_percentage: number;
  overdue: boolean;
}

export interface Purchase {
  id: string;
  purchase_number: string;
  supplier: string | null;
  purchase_date: string;
  total_amount: number;
  payment_method: string;
  receipt_path: string | null;
  notes: string | null;
  items: Array<{
    id: string;
    material_id: string;
    material_name: string;
    category: string;
    unit: string;
    quantity: number;
    unit_cost: number;
    line_total: number;
  }>;
}

export interface Order {
  id: string;
  order_number: string;
  customer_name: string;
  customer_phone: string;
  order_date: string;
  expected_delivery_date: string | null;
  delivery_address: string | null;
  delivery_method: string | null;
  customization_requirements: string | null;
  total_value: number;
  advance_payment: number;
  amount_paid: number;
  outstanding_balance: number;
  payment_status: string;
  order_status: string;
  version: number;
  notes: string | null;
  items: Array<{
    id: string;
    product_id: string;
    product_name: string;
    quantity: number;
    unit_price: number;
    line_total: number;
    customization: string | null;
  }>;
  payments: Array<{
    id: string;
    amount: number;
    payment_type: string;
    payment_method: string;
    paid_at: string;
    reference: string | null;
    notes: string | null;
  }>;
}

export interface CalendarEvent {
  id: string;
  title: string;
  category: string;
  priority: string;
  related_product_id: string | null;
  related_order_id: string | null;
  starts_at: string;
  ends_at: string;
  status: string;
  notes: string | null;
  version: number;
}

export interface DashboardSummary {
  financial: {
    total_investment: number;
    total_expenses: number;
    total_sales: number;
    total_revenue: number;
    total_profit: number;
    outstanding_customer_payments: number;
    available_cash: number;
  };
  production: {
    total_products: number;
    completed_products: number;
    in_progress: number;
    pending: number;
    overdue: number;
    upcoming_deadlines: Array<{ id: string; title: string; deadline: string; status: string }>;
  };
  inventory: {
    total_materials: number;
    available_stock: number;
    low_stock_count: number;
    low_stock: Array<{ id: string; name: string; available: number; minimum: number }>;
  };
  recent_activity: Array<{ id: string; entity_type: string; action: string; occurred_at: string }>;
}
