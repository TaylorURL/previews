import { useEffect, useState } from 'react';
import { todayInHouston } from '../../utils/templates/RestaurantHoursUtility.js';

/** Today's day of the week, known only in the browser, so the prerendered and live pages agree
 * on first paint. */
export function useRestaurantToday() {
  const [today, setToday] = useState(null);
  useEffect(() => setToday(todayInHouston()), []);
  return today;
}
