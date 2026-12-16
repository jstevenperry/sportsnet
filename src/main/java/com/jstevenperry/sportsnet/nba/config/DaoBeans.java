package com.jstevenperry.sportsnet.nba.config;

import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.persistence.TournamentParticipantDao;
import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;
import com.jstevenperry.sportsnet.nba.persistence.NbaSeasonDataFlatFileDao;
import com.jstevenperry.sportsnet.nba.persistence.NbaTournamentParticipantFlatFileDao;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration("nbaDaoBeans")
public class DaoBeans {

    private final AbstractNetworkUtils networkUtils;
    private final SportsnetProperties sportsnetProperties;

    public DaoBeans(@Qualifier("nbaNetworkUtils") final AbstractNetworkUtils networkUtils,
                    final SportsnetProperties sportsnetProperties) {
        this.networkUtils = networkUtils;
        this.sportsnetProperties = sportsnetProperties;
    }

    @Bean("nbaSeasonDataDao")
    public SeasonDataDao<NbaSeasonData> nbaSeasonDataDao() {
        return new NbaSeasonDataFlatFileDao(networkUtils, sportsnetProperties);
    }

    @Bean("nbaTournamentParticipantDao")
    public TournamentParticipantDao nbaTournamentParticipantDao() {
        return new NbaTournamentParticipantFlatFileDao(networkUtils, sportsnetProperties);
    }
}
