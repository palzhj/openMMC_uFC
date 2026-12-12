#include "i2c.h"
#include "i2c_mapping.h"
#include "port.h"
#include "payload.h"

// Data Fields: i2c_interface, state, semaphore
i2c_mux_state_t i2c_mux[I2C_MUX_CNT] = {
  {I2C2_ID, -1, 0}
};

// Data Fields: i2c_interface, mux_bus, enabled
i2c_bus_mapping_t i2c_bus_map[I2C_BUS_CNT] = {
  [I2C_BUS_UNKNOWN_ID]  = {I2C2_ID, -1, 0},
  [I2C_BUS_FMC0_ID]     = {I2C2_ID, 0, 0},
  [I2C_BUS_FMC1_ID]     = {I2C2_ID, 1, 0},
  [I2C_BUS_CLOCK_ID]    = {I2C2_ID, 2, 1},
  [I2C_BUS_FIREFLY_ID]  = {I2C2_ID, 3, 0},
  [I2C_BUS_FPGA_ID]     = {I2C2_ID, 4, 1},
  [I2C_BUS_RTM_ID]      = {I2C2_ID, 5, 1},
  [I2C_BUS_DDR4_ID]     = {I2C2_ID, 6, 0},
  [I2C_BUS_POWER_ID]    = {I2C2_ID, 7, 1},
  [I2C_BUS_MUX_ID]      = {I2C2_ID, -1, 1}
};

// Data Fields: bus_id, i2c_address
i2c_chip_mapping_t i2c_chip_map[I2C_CHIP_CNT] = {
  [CHIP_ID_MUX_0]         = {I2C_BUS_MUX_ID,    0x70},
  [CHIP_ID_FMC0_EEPROM]   = {I2C_BUS_FMC0_ID,   0x50},
  [CHIP_ID_FMC1_EEPROM]   = {I2C_BUS_FMC1_ID,   0x51},
  [CHIP_ID_ADN]           = {I2C_BUS_CLOCK_ID,  0x48},
  [CHIP_ID_SI5345_0]      = {I2C_BUS_CLOCK_ID,  0x68},
  [CHIP_ID_SI5345_1]      = {I2C_BUS_CLOCK_ID,  0x69},
  // [CHIP_ID_FPGA_0]        = {I2C_BUS_FPGA_ID,   0x0},
  [CHIP_ID_TCA9554_JTAG_0]= {I2C_BUS_FPGA_ID,   0x39},
  // [CHIP_ID_FIREFLY_0]     = {I2C_BUS_FIREFLY_ID,0x50},
  // [CHIP_ID_DDR4]        = {I2C_BUS_DDR4_ID,   0x0},
  [CHIP_ID_EEPROM]        = {I2C_BUS_POWER_ID,  0x54},
  [CHIP_ID_PMBUS_0]       = {I2C_BUS_POWER_ID,  0x11},
  [CHIP_ID_TPL0102_0]     = {I2C_BUS_POWER_ID,  0x56},
  /* RTM: 0x70 ch5 -> TCA9548A 0x71 (ch7) -> UCD90124A 0x5B */
  [CHIP_ID_RTM_MUX_1]     = {I2C_BUS_RTM_ID,    RTM_MUX_1_ADDR},
  [CHIP_ID_RTM_UCD]       = {I2C_BUS_RTM_ID,    0x5B},
  [CHIP_ID_RTM_TCA9554]   = {I2C_BUS_RTM_ID,    0x3C}
};

bool i2c_set_mux_bus(uint8_t bus_id, i2c_mux_state_t *i2c_mux, int8_t new_state)
{
  portENABLE_INTERRUPTS();

  if (i2c_mux->i2c_interface == i2c_bus_map[i2c_chip_map[CHIP_ID_MUX_0].bus_id].i2c_interface) {
    uint8_t tca_channel = 1 << new_state;

    /* Select desired channel in the I2C switch */
    /* xI2CMasterWrite returns the number of bytes written (1 = success) */
    if( xI2CMasterWrite( i2c_bus_map[i2c_chip_map[CHIP_ID_MUX_0].bus_id].i2c_interface, i2c_chip_map[CHIP_ID_MUX_0].i2c_address, &tca_channel, 1 ) != 1 ) {
        /* We failed to configure the I2C Mux, release the semaphore */
        xSemaphoreGive( i2c_mux->semaphore );
        return false;
    }
  }

  i2c_mux->state = new_state;
  return true;
}

uint8_t i2c_get_mux_bus(uint8_t bus_id, i2c_mux_state_t *i2c_mux)
{
  if (i2c_mux->i2c_interface == i2c_bus_map[i2c_chip_map[CHIP_ID_MUX_0].bus_id].i2c_interface) {
      /* Include enable bit (fourth bit) on channel selection byte */
      uint8_t tca_channel;

      portENABLE_INTERRUPTS();
      /* Read bus state (other master on the bus may have switched it */
      xI2CMasterRead( i2c_bus_map[i2c_chip_map[CHIP_ID_MUX_0].bus_id].i2c_interface, i2c_chip_map[CHIP_ID_MUX_0].i2c_address, &tca_channel, 1 );

      /* Convert bit position from tca register to actual channel number */
      uint8_t num;
      for (num = 0; num <= 8 ; num++)
      {
      	if (tca_channel & 1 << num)
      		break;
      }
      return num;

  } else {
      return i2c_mux->state;
  }
}

/* Second mux level of the RTM path: the AMC switch 0x70 ch5 reaches the RTM
 * bus, TCA9548A 0x71 then selects the segment the UCD90124A sits on (ch7).
 * There is no cached state: the RTM (and its switch) disappears with the
 * module, and the only user switches it once per poll. */
bool i2c_rtm_mux_select( uint8_t i2c_interface )
{
  uint8_t tca_channel = 1 << RTM_MUX_1_UCD_CHANNEL;

  /* xI2CMasterWrite returns the number of bytes written (1 = success) */
  return xI2CMasterWrite( i2c_interface, RTM_MUX_1_ADDR, &tca_channel, 1 ) == 1;
}

/**
 * @brief I2C interlock for the MP_3V3 <-> payload 3V3 power boundary.
 *
 * The TCA9548A (U59) itself is powered from MP_3V3, but every down-stream
 * channel except ch7 (power) - FMC0/FMC1 (0/1), the clock (2), firefly (3),
 * the FPGA (4), the RTM (5) and DDR4 (6) - has its pull-ups and devices on
 * the payload 3V3.  With MP up and the payload off, selecting one of those
 * channels divides SDA/SCL into the undefined region (~1.65 V) or clamps them
 * through the ESD diodes (~0.7 V), wedging I2C2 until the payload powers up.
 *
 * Until the payload PGOOD is latched (the payload state machine leaves the
 * POWER_GOOD_WAIT state) only the always-powered ch7 may be switched to; the
 * buses that do not select a channel at all are always fine.
 */
bool i2c_bus_allowed( uint8_t bus_id )
{
  if ( dcdc_check_pgood() ) {
    return true;        /* payload 3V3 up: every channel is safe */
  }
  if ( i2c_bus_map[bus_id].mux_bus == -1 ) {
    return true;        /* no channel select (the mux itself / unmapped) */
  }
  return i2c_bus_map[bus_id].mux_bus == i2c_bus_map[I2C_BUS_POWER_ID].mux_bus;
}
