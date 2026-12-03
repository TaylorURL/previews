import { useEffect, useState } from 'react';
import { todayInHouston } from '../../utils/templates/RestaurantHoursUtility.js';

/**
 * Today's day of the week, known only once the page is in a browser, so the
 * prerendered page and the live one agree on first paint.
 */
export function useRestaurantToday() {
  const [today, setToday] = useState(null);
  useEffect(() => setToday(todayInHouston()), []);
  return today;
}
