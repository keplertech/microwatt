-- Instantiate Microwatt's cache_ram with the small geometry used by the core
-- (ROW_BITS=6), not its 2**16-row default.
library ieee;
use ieee.std_logic_1164.all;

entity top is
    port(
        clk     : in  std_logic;
        rd_en   : in  std_logic;
        rd_addr : in  std_logic_vector(5 downto 0);
        rd_data : out std_logic_vector(63 downto 0);
        wr_sel  : in  std_logic_vector(7 downto 0);
        wr_addr : in  std_logic_vector(5 downto 0);
        wr_data : in  std_logic_vector(63 downto 0)
        );
end top;

architecture rtl of top is
begin
    ram : entity work.cache_ram
        generic map(ROW_BITS => 6, WIDTH => 64)
        port map(clk => clk, rd_en => rd_en, rd_addr => rd_addr, rd_data => rd_data,
                 wr_sel => wr_sel, wr_addr => wr_addr, wr_data => wr_data);
end rtl;
